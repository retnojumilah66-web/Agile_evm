from odoo import fields, models


class AgileEvmCapacityReport(models.Model):
    """Rekap jam alokasi vs jam tercatat per peran per Sprint (pengganti aplikasi Planning
    yang hanya tersedia pada edisi Enterprise). Dipakai saat Sprint Planning untuk mencegah
    over-allocation."""
    _name = 'agile.evm.capacity.report'
    _description = 'Rekap Kapasitas per Peran per Sprint'
    _auto = False
    _order = 'project_id, sprint_id, job_id'

    sprint_id = fields.Many2one('agile.evm.sprint', string='Sprint', readonly=True)
    project_id = fields.Many2one('project.project', string='Proyek', readonly=True)
    job_id = fields.Many2one('hr.job', string='Peran', readonly=True)
    planned_hours = fields.Float('Jam Alokasi', readonly=True)
    logged_hours = fields.Float('Jam Tercatat', readonly=True)
    capacity_hours = fields.Float('Kapasitas (jam)', readonly=True)
    over_allocated = fields.Boolean('Over-allocation', readonly=True)

    def init(self):
        cr = self.env.cr
        cr.execute("DROP VIEW IF EXISTS %s" % self._table)
        cr.execute("""
            CREATE OR REPLACE VIEW %s AS (
                WITH planned AS (
                    SELECT t.evm_sprint_id AS sprint_id, pl.job_id AS job_id, SUM(pl.planned_hours) AS hrs
                      FROM agile_evm_plan_line pl
                      JOIN project_task t ON t.id = pl.task_id
                     WHERE t.active = TRUE AND t.evm_sprint_id IS NOT NULL
                     GROUP BY t.evm_sprint_id, pl.job_id
                ), logged AS (
                    SELECT t.evm_sprint_id AS sprint_id, l.evm_job_id AS job_id, SUM(l.unit_amount) AS hrs
                      FROM account_analytic_line l
                      JOIN project_task t ON t.id = l.task_id
                     WHERE t.active = TRUE AND t.evm_sprint_id IS NOT NULL AND l.evm_job_id IS NOT NULL
                     GROUP BY t.evm_sprint_id, l.evm_job_id
                ), keys AS (
                    SELECT sprint_id, job_id FROM planned
                    UNION
                    SELECT sprint_id, job_id FROM logged
                )
                SELECT
                    row_number() OVER (ORDER BY k.sprint_id, k.job_id) AS id,
                    k.sprint_id AS sprint_id,
                    s.project_id AS project_id,
                    k.job_id AS job_id,
                    COALESCE(p.hrs, 0) AS planned_hours,
                    COALESCE(g.hrs, 0) AS logged_hours,
                    COALESCE(j.evm_capacity_hours, 0) * GREATEST(COALESCE(j.evm_headcount, 1), 1) AS capacity_hours,
                    COALESCE(p.hrs, 0) > COALESCE(j.evm_capacity_hours, 0) * GREATEST(COALESCE(j.evm_headcount, 1), 1)
                        AS over_allocated
                FROM keys k
                JOIN agile_evm_sprint s ON s.id = k.sprint_id
                JOIN hr_job j ON j.id = k.job_id
                LEFT JOIN planned p ON p.sprint_id = k.sprint_id AND p.job_id = k.job_id
                LEFT JOIN logged g ON g.sprint_id = k.sprint_id AND g.job_id = k.job_id
            )
        """ % self._table)
