from odoo import api, models


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    @api.model
    def _evm_cost_fname(self):
        """Nama field tarif per jam karyawan (berbeda antar versi Odoo)."""
        for fname in ('hourly_cost', 'timesheet_cost'):
            if fname in self._fields:
                return fname
        return None
