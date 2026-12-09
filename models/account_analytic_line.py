from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class AccountAnalyticLine(models.Model):
    _inherit = 'account.analytic.line'

    # AC = jam timesheet x tarif per jam karyawan. Nilainya diambil dari jurnal analitik
    # bawaan Odoo (field amount bernilai negatif untuk biaya).
    evm_cost = fields.Float(
        'Actual Cost (A-EVM)', compute='_compute_evm_cost', store=True,
        digits=(16, 2), groups='agile_evm.group_evm_finance',
    )

    # Peran (Job Position) karyawan saat jam dicatat. Disimpan di baris timesheet agar laporan
    # kapasitas tidak bergantung pada struktur tabel karyawan (berubah pada Odoo 19).
    evm_job_id = fields.Many2one(
        'hr.job', string='Peran (A-EVM)', compute='_compute_evm_job_id', store=True, index=True,
    )

    @api.depends('employee_id', 'employee_id.job_id')
    def _compute_evm_job_id(self):
        for line in self:
            line.evm_job_id = line.employee_id.sudo().job_id

    @api.depends('amount', 'project_id')
    def _compute_evm_cost(self):
        for line in self:
            line.evm_cost = abs(line.amount or 0.0) if line.project_id else 0.0

    @api.constrains('unit_amount')
    def _check_evm_hours(self):
        for line in self:
            if line.project_id and line.unit_amount < 0:
                raise ValidationError(_('Jam kerja tidak boleh bernilai negatif.'))

    @api.constrains('task_id', 'employee_id')
    def _check_evm_task_owner(self):
        """Pengembang hanya mengisi timesheet pada task yang ditugaskan kepadanya."""
        if self.env.su:
            return
        user = self.env.user
        if user.has_group('agile_evm.group_evm_manager'):
            return
        for line in self:
            task = line.task_id
            if line.project_id and task and task.task_code and task.user_ids and user not in task.user_ids:
                raise ValidationError(
                    _('Anda hanya dapat mencatat jam kerja pada task yang ditugaskan kepada Anda.'))
