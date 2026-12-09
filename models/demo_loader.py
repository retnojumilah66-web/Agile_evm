import csv
import io
import logging
import secrets
from datetime import timedelta

from odoo import api, fields, models
from odoo.tools import file_open

_logger = logging.getLogger(__name__)

PROJECT_NAME = '[DEMO] Core Banking Microservices'
DEV_GROUPS = ['base.group_user', 'project.group_project_user', 'hr_timesheet.group_hr_timesheet_user']
PM_GROUPS = ['base.group_user', 'project.group_project_user', 'hr_timesheet.group_hr_timesheet_user',
             'agile_evm.group_evm_manager']
FIN_GROUPS = ['base.group_user', 'agile_evm.group_evm_finance']
GROUPS_BY_TYPE = {'dev': DEV_GROUPS, 'pm': PM_GROUPS, 'fin': FIN_GROUPS}


class AgileEvmDemo(models.AbstractModel):
    """Pemuat data demo dari berkas CSV pada folder demo_data/ (ganti CSV dengan data Anda sendiri).

    Cara pakai (PowerShell):
        echo "print(env['agile.evm.demo'].load_demo()); env.cr.commit()" | docker compose run --rm -T web odoo shell -d minhng.info
    """
    _name = 'agile.evm.demo'
    _description = 'Pemuat data demo A-EVM'

    @api.model
    def _read_csv(self, name):
        with file_open('agile_evm/demo_data/%s' % name, 'rb') as handle:
            text = handle.read().decode('utf-8')
        return list(csv.DictReader(io.StringIO(text)))

    @api.model
    def load_demo(self, password=None, start_date=None):
        self = self.sudo()
        env = self.env
        if env['project.project'].search([('name', '=', PROJECT_NAME)], limit=1):
            return {'status': 'Data demo sudah ada. Hapus proyek [DEMO] bila ingin memuat ulang.'}

        password = password or secrets.token_urlsafe(10)
        today = fields.Date.context_today(self)
        base = start_date or (today - timedelta(days=56))

        # ---- 1. Peran (Job Position) + tarif peran + kapasitas
        Job = env['hr.job']
        jobs = {}
        for row in self._read_csv('jobs.csv'):
            job = Job.search([('name', '=', row['name'])], limit=1) or Job.create({'name': row['name']})
            job.write({'evm_hourly_rate': float(row['hourly_rate']),
                       'evm_capacity_hours': float(row['capacity_hours']),
                       'evm_headcount': int(row.get('headcount') or 1)})
            jobs[row['name']] = job

        # ---- 2. Pengguna + karyawan (tarif per jam pada profil karyawan = tarif peran)
        Users = env['res.users']
        gfield = 'group_ids' if 'group_ids' in Users._fields else 'groups_id'
        cost_field = env['hr.employee']._evm_cost_fname()
        users = {}
        employees = {}
        for row in self._read_csv('people.csv'):
            user = Users.search([('login', '=', row['login'])], limit=1)
            if not user:
                group_ids = [env.ref(x).id for x in GROUPS_BY_TYPE[row['type']]]
                user = Users.with_context(no_reset_password=True).create({
                    'name': row['name'], 'login': row['login'], 'email': row['login'],
                    'password': password, gfield: [(6, 0, group_ids)],
                })
            employee = env['hr.employee'].search([('user_id', '=', user.id)], limit=1)
            if not employee:
                employee = env['hr.employee'].create({'name': row['name'], 'user_id': user.id})
            values = {'name': row['name'], 'job_id': jobs[row['job']].id}
            if cost_field:
                values[cost_field] = jobs[row['job']].evm_hourly_rate
            employee.write(values)
            users[row['login']] = user
            employees[row['login']] = employee

        # ---- 3. Proyek (Timesheets aktif -> akun analitik proyek) + tahapan Kanban
        pm_user = next((u for login, u in users.items() if login.startswith('pm')), env.user)
        project = env['project.project'].create({
            'name': PROJECT_NAME, 'allow_timesheets': True, 'privacy_visibility': 'employees',
            'user_id': pm_user.id,
        })
        stages = {}
        for seq, name in enumerate(['Backlog', 'In Progress', 'Review', 'Done'], start=1):
            stages[name] = env['project.task.type'].create({
                'name': name, 'sequence': seq, 'project_ids': [(4, project.id)]})

        # ---- 4. Sprint (2 minggu)
        sprints = {}
        for row in self._read_csv('sprints.csv'):
            seq = int(row['sequence'])
            start = base + timedelta(days=14 * (seq - 1))
            sprints[seq] = env['agile.evm.sprint'].create({
                'name': row['name'], 'project_id': project.id, 'sequence': seq,
                'date_start': start, 'date_end': start + timedelta(days=13)})

        # ---- 5. Task, alokasi jam per peran, timesheet, status Done
        plans = {}
        for row in self._read_csv('plan_lines.csv'):
            plans.setdefault(row['task_code'], []).append(row)
        sheets = {}
        for row in self._read_csv('timesheets.csv'):
            sheets.setdefault(row['task_code'], []).append(row)

        Task = env['project.task']
        for row in self._read_csv('tasks.csv'):
            assignees = [users[a].id for a in row['assignees'].split(';') if a]
            task = Task.create({
                'name': '%s %s' % (row['code'], row['name']), 'task_code': row['code'],
                'story_points': int(row['story_points']), 'project_id': project.id,
                'stage_id': stages['In Progress'].id, 'evm_sprint_id': sprints[int(row['sprint'])].id,
                'user_ids': [(6, 0, assignees)],
            })
            for plan in plans.get(row['code'], []):
                env['agile.evm.plan.line'].create({
                    'task_id': task.id, 'job_id': jobs[plan['job']].id,
                    'planned_hours': float(plan['hours'])})
            for sheet in sheets.get(row['code'], []):
                sprint = sprints[int(sheet['sprint'])]
                env['account.analytic.line'].create({
                    'name': sheet['description'], 'project_id': project.id, 'task_id': task.id,
                    'employee_id': employees[sheet['login']].id, 'unit_amount': float(sheet['hours']),
                    'date': sprint.date_start + timedelta(days=int(sheet['day'])),
                })
            if row['done_sprint']:
                done_sprint = sprints[int(row['done_sprint'])]
                task.write({'state': '1_done', 'stage_id': stages['Done'].id,
                            'evm_done_date': done_sprint.date_start + timedelta(days=int(row['done_day']))})

        env.flush_all()
        report = {}
        for rec in env['agile.evm.sprint.report'].search([('project_id', '=', project.id)]):
            report[rec.sprint_id.name] = {
                'PV': rec.planned_value, 'EV': rec.earned_value, 'AC': rec.actual_cost,
                'SPI': round(rec.spi, 2), 'CPI': round(rec.cpi, 2)}
        return {'status': 'OK', 'password_semua_akun_demo': password,
                'logins': sorted(users), 'laporan_A_EVM_kumulatif': report}
