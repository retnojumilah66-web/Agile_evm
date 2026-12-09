from odoo import api, fields, models, _
from odoo.exceptions import AccessError, ValidationError


class ProjectTask(models.Model):
    _inherit = 'project.task'

    task_code = fields.Char('Kode Task', copy=False, index=True, tracking=True,
                            help='Contoh: TSK-01. Wajib unik per proyek.')
    story_points = fields.Integer('Story Points', tracking=True)
    evm_sprint_id = fields.Many2one(
        'agile.evm.sprint', string='Sprint', tracking=True, index=True,
        domain="[('project_id', '=', project_id)]",
    )
    evm_done_date = fields.Date('Tanggal Done', copy=False,
                                help='Terisi otomatis saat status Done; dipakai untuk EV kumulatif per Sprint.')
    evm_plan_line_ids = fields.One2many(
        'agile.evm.plan.line', 'task_id', string='Alokasi Jam per Peran',
        groups='agile_evm.group_evm_finance',
    )
    evm_planned_cost = fields.Float(
        'Planned Value (Rp)', compute='_compute_evm_planned_cost', store=True,
        digits=(16, 2), groups='agile_evm.group_evm_finance',
    )
    evm_actual_cost = fields.Float(
        'Actual Cost (Rp)', compute='_compute_evm_actual_cost', store=True,
        digits=(16, 2), groups='agile_evm.group_evm_finance',
    )
    evm_earned_value = fields.Float(
        'Earned Value (Rp)', compute='_compute_evm_earned_value', store=True,
        digits=(16, 2), groups='agile_evm.group_evm_finance',
    )
    evm_overtime = fields.Boolean('Overtime', compute='_compute_evm_overtime')

    @api.model
    def _evm_hours_per_sp(self):
        value = self.env['ir.config_parameter'].sudo().get_param('agile_evm.hours_per_story_point', '8')
        try:
            return float(value)
        except ValueError:
            return 8.0

    # ------------------------------------------------------------ perhitungan
    @api.depends('evm_plan_line_ids.planned_cost')
    def _compute_evm_planned_cost(self):
        for task in self:
            task.evm_planned_cost = sum(task.evm_plan_line_ids.mapped('planned_cost'))

    @api.depends('timesheet_ids.evm_cost')
    def _compute_evm_actual_cost(self):
        for task in self:
            task.evm_actual_cost = sum(task.timesheet_ids.mapped('evm_cost'))

    @api.depends('state', 'evm_planned_cost')
    def _compute_evm_earned_value(self):
        # Aturan pengakuan 0/100: anggaran diakui penuh hanya bila task berstatus Done
        for task in self:
            task.evm_earned_value = task.evm_planned_cost if task.state == '1_done' else 0.0

    @api.depends('effective_hours', 'allocated_hours')
    def _compute_evm_overtime(self):
        for task in self:
            task.evm_overtime = bool(task.allocated_hours) and task.effective_hours > task.allocated_hours

    # ------------------------------------------------------------ Story Points -> jam
    @api.onchange('story_points')
    def _onchange_story_points(self):
        self.allocated_hours = (self.story_points or 0) * self._evm_hours_per_sp()

    def _evm_sync_done_date(self):
        today = fields.Date.context_today(self)
        for task in self:
            if task.state == '1_done' and not task.evm_done_date:
                task.evm_done_date = today
            elif task.state != '1_done' and task.evm_done_date:
                task.evm_done_date = False

    @api.model_create_multi
    def create(self, vals_list):
        hours_per_sp = self._evm_hours_per_sp()
        for vals in vals_list:
            if vals.get('story_points') and 'allocated_hours' not in vals:
                vals['allocated_hours'] = vals['story_points'] * hours_per_sp
        tasks = super().create(vals_list)
        tasks._evm_sync_done_date()
        return tasks

    def write(self, vals):
        if 'story_points' in vals and 'allocated_hours' not in vals:
            vals = dict(vals, allocated_hours=(vals['story_points'] or 0) * self._evm_hours_per_sp())
        if vals.get('active') is False and not self.env.su \
                and not self.env.user.has_group('agile_evm.group_evm_manager'):
            raise AccessError(_('Hanya Project Manager atau Administrator yang dapat mengarsipkan task.'))
        res = super().write(vals)
        if 'state' in vals:
            self._evm_sync_done_date()
        return res

    @api.constrains('task_code', 'story_points', 'user_ids', 'evm_sprint_id', 'project_id')
    def _check_evm_task(self):
        for task in self:
            if not task.task_code:
                continue
            if task.story_points <= 0:
                raise ValidationError(_('Story Points harus bilangan bulat lebih besar dari 0.'))
            if not task.user_ids:
                raise ValidationError(_('Assignee wajib diisi.'))
            if not task.evm_sprint_id:
                raise ValidationError(_('Sprint wajib diisi.'))
            dup = self.with_context(active_test=False).search_count([
                ('task_code', '=', task.task_code),
                ('project_id', '=', task.project_id.id),
                ('id', '!=', task.id),
            ])
            if dup:
                raise ValidationError(_('Kode task %s sudah digunakan pada proyek ini.', task.task_code))
