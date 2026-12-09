from odoo import fields, models


class AgileEvmSprintReport(models.Model):
    """Laporan A-EVM kumulatif sampai akhir Sprint ke-n (Tabel 2 dan Tabel 8 paper).

    PV = anggaran task yang dijadwalkan pada Sprint 1..n
    EV = anggaran task berstatus Done dengan tanggal Done <= akhir Sprint n (aturan 0/100)
    AC = jam timesheet x tarif per jam karyawan sampai akhir Sprint n
    Hanya task aktif; task yang diarsipkan keluar dari perhitungan.
    """
    _name = 'agile.evm.sprint.report'
    _description = 'Laporan A-EVM per Sprint'
    _auto = False
    _order = 'project_id, sequence'

    sprint_id = fields.Many2one('agile.evm.sprint', string='Sprint', readonly=True)
    project_id = fields.Many2one('project.project', string='Proyek', readonly=True)
    sequence = fields.Integer('Urutan', readonly=True)
    date_end = fields.Date('Akhir Sprint', readonly=True)
    planned_value = fields.Float('PV', readonly=True, groups='agile_evm.group_evm_finance')
    earned_value = fields.Float('EV', readonly=True, groups='agile_evm.group_evm_finance')
    actual_cost = fields.Float('AC', readonly=True, groups='agile_evm.group_evm_finance')
    schedule_variance = fields.Float('SV (EV - PV)', readonly=True, groups='agile_evm.group_evm_finance')
    cost_variance = fields.Float('CV (EV - AC)', readonly=True, groups='agile_evm.group_evm_finance')
    spi = fields.Float('SPI (EV/PV)', readonly=True, digits=(16, 2), groups='agile_evm.group_evm_finance')
    cpi = fields.Float('CPI (EV/AC)', readonly=True, digits=(16, 2), groups='agile_evm.group_evm_finance')

    def init(self):
        cr = self.env.cr
        cr.execute("DROP VIEW IF EXISTS %s" % self._table)
        cr.execute("""
            CREATE OR REPLACE VIEW %s AS (
                SELECT
                    x.id AS id,
                    x.id AS sprint_id,
                    x.project_id AS project_id,
                    x.sequence AS sequence,
                    x.date_end AS date_end,
                    x.pv AS planned_value,
                    x.ev AS earned_value,
                    x.ac AS actual_cost,
                    x.ev - x.pv AS schedule_variance,
                    x.ev - x.ac AS cost_variance,
                    CASE WHEN x.pv > 0 THEN x.ev::float / x.pv END AS spi,
                    CASE WHEN x.ac > 0 THEN x.ev::float / x.ac END AS cpi
                FROM (
                    SELECT
                        s.id AS id,
                        s.project_id AS project_id,
                        s.sequence AS sequence,
                        s.date_end AS date_end,
                        (SELECT COALESCE(SUM(t.evm_planned_cost), 0)
                           FROM project_task t
                           JOIN agile_evm_sprint ts ON ts.id = t.evm_sprint_id
                          WHERE t.project_id = s.project_id AND t.active = TRUE
                            AND ts.sequence <= s.sequence) AS pv,
                        (SELECT COALESCE(SUM(t.evm_planned_cost), 0)
                           FROM project_task t
                          WHERE t.project_id = s.project_id AND t.active = TRUE
                            AND t.evm_sprint_id IS NOT NULL
                            AND t.state = '1_done'
                            AND t.evm_done_date IS NOT NULL
                            AND t.evm_done_date <= s.date_end) AS ev,
                        (SELECT COALESCE(SUM(l.evm_cost), 0)
                           FROM account_analytic_line l
                           JOIN project_task t ON t.id = l.task_id
                          WHERE t.project_id = s.project_id AND t.active = TRUE
                            AND t.evm_sprint_id IS NOT NULL
                            AND l.date <= s.date_end) AS ac
                    FROM agile_evm_sprint s
                ) x
            )
        """ % self._table)
