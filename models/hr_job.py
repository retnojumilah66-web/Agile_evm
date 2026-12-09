from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class HrJob(models.Model):
    """Role tim = Job Position pada modul Employees (multi-role costing)."""
    _inherit = 'hr.job'

    evm_hourly_rate = fields.Float(
        'Tarif Peran (Rp/jam)', digits=(16, 2), groups='agile_evm.group_evm_finance',
        help='Dipakai menghitung BAC/PV dari jam alokasi per peran. '
             'Tarif AC tetap diambil dari tarif per jam pada profil karyawan.',
    )
    evm_capacity_hours = fields.Float(
        'Kapasitas per Orang per Sprint (jam)', default=80.0,
        help='Dasar deteksi over-allocation: 2 minggu x 5 hari x 8 jam = 80 jam.',
    )

    evm_headcount = fields.Integer(
        'Jumlah Orang pada Peran', default=1,
        help='Kapasitas peran per Sprint = kapasitas per orang x jumlah orang.',
    )

    @api.constrains('evm_hourly_rate')
    def _check_evm_hourly_rate(self):
        for job in self:
            if job.evm_hourly_rate < 0:
                raise ValidationError(_('Tarif peran tidak boleh negatif.'))

    def action_apply_rate_to_employees(self):
        """Menyalin tarif peran ke tarif per jam pada profil seluruh karyawan berjabatan ini."""
        Employee = self.env['hr.employee'].sudo()
        fname = Employee._evm_cost_fname()
        if not fname:
            raise UserError(_('Field tarif per jam karyawan tidak ditemukan pada instalasi Odoo ini.'))
        for job in self:
            Employee.search([('job_id', '=', job.id)]).write({fname: job.evm_hourly_rate})
        return True
