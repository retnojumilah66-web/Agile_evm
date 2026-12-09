from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class AgileEvmSprint(models.Model):
    """Penanda Sprint (dua minggu), terpisah dari tahapan Kanban."""
    _name = 'agile.evm.sprint'
    _description = 'Sprint A-EVM'
    _order = 'project_id, sequence'

    name = fields.Char('Nama Sprint', required=True)
    project_id = fields.Many2one('project.project', string='Proyek', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer('Urutan Sprint', required=True, default=1)
    date_start = fields.Date('Mulai', required=True)
    date_end = fields.Date('Selesai', required=True)
    task_ids = fields.One2many('project.task', 'evm_sprint_id', string='Task')

    @api.constrains('date_start', 'date_end')
    def _check_dates(self):
        for sprint in self:
            if sprint.date_end < sprint.date_start:
                raise ValidationError(_('Tanggal selesai Sprint tidak boleh lebih awal dari tanggal mulai.'))

    @api.constrains('project_id', 'sequence')
    def _check_sequence_unique(self):
        for sprint in self:
            dup = self.search_count([('project_id', '=', sprint.project_id.id),
                                     ('sequence', '=', sprint.sequence), ('id', '!=', sprint.id)])
            if dup:
                raise ValidationError(_('Urutan Sprint %s sudah dipakai pada proyek ini.', sprint.sequence))
