from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class AgileEvmPlanLine(models.Model):
    """Distribusi jam alokasi task ke peran (Tabel 2: Allocated Hours didistribusikan ke peran)."""
    _name = 'agile.evm.plan.line'
    _description = 'Alokasi Jam per Peran pada Task'

    task_id = fields.Many2one('project.task', string='Task', required=True, ondelete='cascade', index=True)
    job_id = fields.Many2one('hr.job', string='Peran (Job Position)', required=True)
    planned_hours = fields.Float('Jam Alokasi', required=True)
    planned_cost = fields.Float(
        'Anggaran (Jam x Tarif Peran)', compute='_compute_planned_cost', store=True,
        digits=(16, 2), groups='agile_evm.group_evm_finance',
    )

    @api.depends('planned_hours', 'job_id.evm_hourly_rate')
    def _compute_planned_cost(self):
        for line in self:
            line.planned_cost = line.planned_hours * (line.job_id.evm_hourly_rate or 0.0)

    @api.constrains('planned_hours')
    def _check_planned_hours(self):
        for line in self:
            if line.planned_hours <= 0:
                raise ValidationError(_('Jam alokasi harus lebih besar dari 0.'))
