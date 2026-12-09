import csv
import io

from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase
from odoo.tools import file_open


def _read_csv(name):
    with file_open('agile_evm/demo_data/%s' % name, 'rb') as handle:
        return list(csv.DictReader(io.StringIO(handle.read().decode('utf-8'))))


@tagged('post_install', '-at_install')
class TestAgileEvm(TransactionCase):
    """Skenario uji mengikuti Tabel 3 paper (U-01 s.d. U-10)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.fname = cls.env['hr.employee']._evm_cost_fname()
        Job = cls.env['hr.job']
        cls.jobs = {
            'SA': Job.create({'name': 'T Software Architect', 'evm_hourly_rate': 150000}),
            'BE': Job.create({'name': 'T Backend Developer', 'evm_hourly_rate': 120000}),
            'QA': Job.create({'name': 'T QA Engineer', 'evm_hourly_rate': 100000}),
            'DO': Job.create({'name': 'T DevOps Engineer', 'evm_hourly_rate': 130000}),
        }
        cls.emps = {}
        for key, job in cls.jobs.items():
            vals = {'name': 'Emp %s' % key, 'job_id': job.id}
            if cls.fname:
                vals[cls.fname] = job.evm_hourly_rate
            cls.emps[key] = cls.env['hr.employee'].create(vals)
        cls.project = cls.env['project.project'].create({'name': '[TEST] Core Banking', 'allow_timesheets': True})
        cls.sprint1 = cls.env['agile.evm.sprint'].create({
            'name': 'Sprint 1', 'project_id': cls.project.id, 'sequence': 1,
            'date_start': '2026-01-05', 'date_end': '2026-01-18'})
        cls.assignee = cls.env.ref('base.user_admin')

    def _task(self, code='TSK-T1', sp=5, **extra):
        vals = {'name': 'Task %s' % code, 'task_code': code, 'story_points': sp,
                'project_id': self.project.id, 'evm_sprint_id': self.sprint1.id,
                'user_ids': [(6, 0, [self.assignee.id])]}
        vals.update(extra)
        return self.env['project.task'].create(vals)

    def _plan(self, task, hours_by_role):
        for key, hours in hours_by_role.items():
            self.env['agile.evm.plan.line'].create({
                'task_id': task.id, 'job_id': self.jobs[key].id, 'planned_hours': hours})

    def _log(self, task, key, hours, date='2026-01-07'):
        return self.env['account.analytic.line'].create({
            'name': 'Work', 'project_id': self.project.id, 'task_id': task.id,
            'employee_id': self.emps[key].id, 'unit_amount': hours, 'date': date})

    # U-01
    def test_u01_project_has_analytic_account(self):
        self.assertTrue('account_id' not in self.project._fields or self.project.account_id)

    # U-03
    def test_u03_story_points_to_allocated_hours(self):
        self.assertEqual(self._task(sp=8).allocated_hours, 64.0)
        task = self._task(code='TSK-T2', sp=12)
        self.assertEqual(task.allocated_hours, 96.0)

    # U-04
    def test_u04_rate_saved_per_role(self):
        self.assertEqual(self.jobs['SA'].evm_hourly_rate, 150000)
        if self.fname:
            self.assertEqual(self.emps['SA'][self.fname], 150000)

    # validasi
    def test_validations(self):
        with self.assertRaises(ValidationError):   # Assignee kosong
            self.env['project.task'].create({
                'name': 'x', 'task_code': 'TSK-X', 'story_points': 3,
                'project_id': self.project.id, 'evm_sprint_id': self.sprint1.id})
        self._task(code='TSK-DUP')
        with self.assertRaises(ValidationError):   # kode ganda
            self._task(code='TSK-DUP')
        with self.assertRaises(ValidationError):   # jam negatif
            self._log(self._task(code='TSK-NEG'), 'SA', -5)

    # U-07 + Tabel 6 paper: TSK-01 (8 SP; alokasi 32/16/8/8 -> PV Rp8.560.000; realisasi 36/16/8/8 -> AC Rp9.160.000)
    def test_u07_u08_paper_table6_tsk01(self):
        task = self._task(code='TSK-01', sp=8)
        self._plan(task, {'SA': 32, 'BE': 16, 'QA': 8, 'DO': 8})
        for key, hours in {'SA': 36, 'BE': 16, 'QA': 8, 'DO': 8}.items():
            self._log(task, key, hours)
        task.write({'state': '1_done'})
        self.assertAlmostEqual(task.evm_planned_cost, 8560000.0)
        self.assertAlmostEqual(task.evm_actual_cost, 9160000.0)
        self.assertAlmostEqual(task.evm_earned_value, 8560000.0)

    # Tabel 6 paper: realisasi sementara TSK-02 = 16 jam SA + 16 jam BE -> AC Rp4.320.000; EV = 0 (In Progress)
    def test_paper_table6_tsk02_in_progress(self):
        task = self._task(code='TSK-02', sp=12)
        self._plan(task, {'SA': 40, 'BE': 32, 'QA': 16, 'DO': 8})
        self._log(task, 'SA', 16)
        self._log(task, 'BE', 16)
        self.assertAlmostEqual(task.evm_actual_cost, 4320000.0)
        self.assertEqual(task.evm_earned_value, 0.0)

    # U-09 + U-10: SPI, CPI dan laporan per Sprint
    def test_u09_u10_sprint_report(self):
        task = self._task(code='TSK-R1', sp=8)
        self._plan(task, {'SA': 32, 'BE': 16, 'QA': 8, 'DO': 8})
        for key, hours in {'SA': 36, 'BE': 16, 'QA': 8, 'DO': 8}.items():
            self._log(task, key, hours)
        task.write({'state': '1_done', 'evm_done_date': '2026-01-16'})
        self.env.flush_all()
        rep = self.env['agile.evm.sprint.report'].search([('sprint_id', '=', self.sprint1.id)])
        self.assertAlmostEqual(rep.planned_value, 8560000.0)
        self.assertAlmostEqual(rep.earned_value, 8560000.0)
        self.assertAlmostEqual(rep.actual_cost, 9160000.0)
        self.assertAlmostEqual(rep.spi, 1.0)
        self.assertAlmostEqual(rep.cpi, 8560000.0 / 9160000.0, places=4)

    # task diarsipkan keluar dari laporan
    def test_archived_task_excluded(self):
        task = self._task(code='TSK-A1', sp=5)
        self._plan(task, {'SA': 40})
        self._log(task, 'SA', 40)
        self.env.flush_all()
        rep = self.env['agile.evm.sprint.report'].search([('sprint_id', '=', self.sprint1.id)])
        self.assertAlmostEqual(rep.actual_cost, 6000000.0)
        task.write({'active': False})
        self.env.flush_all()
        rep = self.env['agile.evm.sprint.report'].search([('sprint_id', '=', self.sprint1.id)])
        self.assertAlmostEqual(rep.actual_cost, 0.0)

    # rekap kapasitas / over-allocation
    def test_capacity_over_allocation(self):
        self.jobs['SA'].evm_capacity_hours = 80
        task = self._task(code='TSK-C1', sp=13)
        self._plan(task, {'SA': 104})
        self.env.flush_all()
        rec = self.env['agile.evm.capacity.report'].search(
            [('sprint_id', '=', self.sprint1.id), ('job_id', '=', self.jobs['SA'].id)])
        self.assertEqual(rec.planned_hours, 104)
        self.assertTrue(rec.over_allocated)

    # perbandingan dengan hitungan manual dari CSV demo (selisih relatif <= 1%)
    def test_demo_dataset_matches_manual_calculation(self):
        result = self.env['agile.evm.demo'].load_demo(password='Test#12345')
        self.assertEqual(result['status'], 'OK')
        rates = {r['name']: float(r['hourly_rate']) for r in _read_csv('jobs.csv')}
        plan_cost, task_sprint, task_done = {}, {}, {}
        for row in _read_csv('plan_lines.csv'):
            plan_cost[row['task_code']] = plan_cost.get(row['task_code'], 0) + float(row['hours']) * rates[row['job']]
        for row in _read_csv('tasks.csv'):
            task_sprint[row['code']] = int(row['sprint'])
            task_done[row['code']] = int(row['done_sprint']) if row['done_sprint'] else 99
        people = {r['login']: r['job'] for r in _read_csv('people.csv')}
        sheets = _read_csv('timesheets.csv')
        for n in range(1, 5):
            pv = sum(c for t, c in plan_cost.items() if task_sprint[t] <= n)
            ev = sum(c for t, c in plan_cost.items() if task_done[t] <= n)
            ac = sum(float(s['hours']) * rates[people[s['login']]] for s in sheets if int(s['sprint']) <= n)
            row = result['laporan_A_EVM_kumulatif']['Sprint %d' % n]
            for expected, actual in ((pv, row['PV']), (ev, row['EV']), (ac, row['AC'])):
                self.assertLessEqual(abs(actual - expected) / expected, 0.01)
            self.assertAlmostEqual(row['SPI'], round(ev / pv, 2), places=2)
            self.assertAlmostEqual(row['CPI'], round(ev / ac, 2), places=2)
