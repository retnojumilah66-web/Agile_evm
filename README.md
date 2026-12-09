# Agile EVM (Hybrid A-EVM Framework for Odoo 19)

Modul Odoo 19 untuk menerapkan framework **Hybrid Agile–Earned Value Management (A-EVM)** pada manajemen proyek perangkat lunak, berdasarkan paper:

> *"Bridging Agile Flexibility and ERP Governance: A Hybrid A-EVM Framework Implemented in Odoo 19 Project"*

Dikembangkan oleh **Kelompok 1 - Project Management** (`LGPL-3`, versi `19.0.1.0.0`).

---

## Fitur Utama

1. **Konversi Story Points ke Allocated Hours**
   - Secara otomatis mengonversi `story_points` pada task menjadi `allocated_hours` dengan rasio default **1 Story Point = 8 jam** (dikonfigurasi melalui `ir.config_parameter` dengan key `agile_evm.hours_per_story_point`).
   - Menyediakan indikator **Overtime** (`evm_overtime`) apabila `effective_hours` melebihi `allocated_hours`.

2. **Multi-Role Costing berbasis Job Position (`hr.job`)**
   - Setiap jabatan (`hr.job`) berfungsi sebagai peran tim dengan atribut:
     - `evm_hourly_rate`: tarif peran per jam (Rp/jam) untuk menghitung **BAC / PV**.
     - `evm_capacity_hours`: kapasitas per orang per Sprint (default `80.0` jam = 2 minggu × 5 hari × 8 jam).
     - `evm_headcount`: jumlah personel pada peran tersebut.
   - Tombol **"Terapkan tarif ke profil karyawan"** (`action_apply_rate_to_employees`) menyalin `evm_hourly_rate` ke field tarif karyawan (`hourly_cost` atau `timesheet_cost`).

3. **Manajemen Sprint (`agile.evm.sprint`)**
   - Entitas Sprint berjangka waktu (`date_start`, `date_end`) per proyek dengan urutan (`sequence`), terpisah dari tahapan papan Kanban (`project.task.type`).
   - Dilengkapi validasi tanggal selesai tidak boleh mendahului tanggal mulai serta keunikan urutan Sprint per proyek.

4. **Perhitungan Nilai A-EVM pada Task (`project.task`)**
   - **Planned Value / PV (`evm_planned_cost`):** Total dari baris alokasi peran pada task (`agile.evm.plan.line`), yaitu `planned_hours × evm_hourly_rate`.
   - **Actual Cost / AC (`evm_actual_cost`):** Dihitung dari biaya jurnal analitik timesheet (`account.analytic.line.evm_cost = abs(amount)`).
   - **Earned Value / EV (`evm_earned_value`):** Menggunakan aturan pengakuan **0/100** — bernilai penuh (`evm_planned_cost`) hanya ketika task berstatus **Done** (`state == '1_done'`), serta otomatis mengisi `evm_done_date`.

5. **Laporan A-EVM Kumulatif per Sprint (`agile.evm.sprint.report`)**
   - SQL View (`_auto = False`) yang menyajikan metrik kumulatif dari Sprint 1 hingga akhir Sprint ke-*n* (hanya menghitung task aktif):
     - **PV** (*Planned Value*), **EV** (*Earned Value*), **AC** (*Actual Cost*)
     - **SV** (`EV - PV`), **CV** (`EV - AC`)
     - **SPI** (`EV / PV`), **CPI** (`EV / AC`)
   - Tersedia dalam tampilan **List** dan **Graph** (grafik garis *Actual Cost* kumulatif per Sprint).

6. **Rekap Kapasitas per Peran (`agile.evm.capacity.report`)**
   - SQL View pengganti modul *Planning* (Odoo Enterprise) untuk memantau beban kerja saat *Sprint Planning*:
     - Membandingkan `planned_hours` (jam alokasi), `logged_hours` (jam timesheet tercatat), dan `capacity_hours` (`evm_capacity_hours × evm_headcount`).
     - Menandai baris sebagai **Over-allocation** (`over_allocated`) bila jam alokasi melebihi kapasitas peran.
   - Tersedia dalam tampilan **Pivot** dan **List**.

7. **Validasi & Hak Akses (RBAC)**
   - **Pengguna / Developer (`base.group_user`):** Dapat melihat Sprint dan mengisi timesheet hanya pada task yang ditugaskan kepadanya (`user_ids`), dengan validasi jam kerja tidak boleh negatif (`unit_amount >= 0`). Kolom biaya tersembunyi.
   - **Financial Controller (`agile_evm.group_evm_finance`):** Melihat tarif peran, rincian alokasi biaya task (`PV`, `EV`, `AC`), serta menu **Laporan A-EVM per Sprint** dan **Rekap Kapasitas per Peran**.
   - **Project Manager (`agile_evm.group_evm_manager`):** Mencakup seluruh hak Financial Controller + Project/Timesheet Manager; dapat membuat/mengubah Sprint, alokasi jam per peran, serta mengarsipkan task. Hak ini otomatis dimiliki oleh **Administrator** (`base.group_system`).
   - **Validasi Task:** Jika `task_code` diisi, task wajib memiliki `story_points > 0`, minimal satu assignee (`user_ids`), `evm_sprint_id`, dan `task_code` yang unik dalam satu proyek.

---

## Dependensi

- **Odoo:** `19.0`
- **Modul Odoo:** `project`, `hr`, `hr_timesheet`

---

## Struktur Proyek

```text
agile_evm/
├── __init__.py
├── __manifest__.py
├── data/
│   └── agile_evm_data.xml          # Parameter default (1 SP = 8 jam)
├── demo_data/
│   ├── jobs.csv                    # Peran, tarif, kapasitas, dan headcount demo
│   ├── people.csv                  # Akun & karyawan demo (dev, pm, fin)
│   ├── sprints.csv                 # Daftar Sprint (Sprint 1–4)
│   ├── tasks.csv                   # Task backlog & status penyelesaian
│   ├── plan_lines.csv              # Alokasi jam per peran tiap task
│   └── timesheets.csv              # Realisasi jam kerja tiap Sprint
├── models/
│   ├── __init__.py
│   ├── account_analytic_line.py    # Perhitungan AC & peran pada baris timesheet
│   ├── capacity_report.py          # SQL View rekap kapasitas per peran/Sprint
│   ├── demo_loader.py              # AbstractModel pemuat data demo dari CSV
│   ├── hr_employee.py              # Deteksi nama field tarif karyawan
│   ├── hr_job.py                   # Tarif peran, kapasitas, headcount
│   ├── plan_line.py                # Model agile.evm.plan.line
│   ├── project_task.py             # Field, perhitungan & validasi A-EVM di task
│   ├── sprint.py                   # Model agile.evm.sprint
│   └── sprint_report.py            # SQL View laporan A-EVM kumulatif per Sprint
├── security/
│   ├── agile_evm_security.xml      # Grup keamanan Finance & Project Manager
│   └── ir.model.access.csv         # Hak akses CRUD tiap model
├── tests/
│   ├── __init__.py
│   └── test_agile_evm.py           # Unit & integration test (skenario U-01 s.d. U-10)
└── views/
    └── agile_evm_views.xml         # Form, List, Pivot, Graph, dan Menu Odoo
```

---

## Instalasi & Penggunaan

1. Salin atau mount folder `agile_evm` ke direktori `addons` Odoo 19 Anda.
2. Aktifkan *Developer Mode* di Odoo, lalu jalankan **Apps → Update Apps List**.
3. Cari **Agile EVM** dan klik **Install**.
4. Akses fitur modul melalui:
   - **Employees → Configuration → Job Positions:** Atur `evm_hourly_rate`, `evm_capacity_hours`, dan `evm_headcount` pada grup *Agile-EVM (multi-role costing)*.
   - **Project → Agile-EVM → Sprint:** Buat Sprint beserta rentang tanggalnya.
   - **Project → Tasks (Tab Agile-EVM):** Isi `Kode Task`, `Story Points`, `Sprint`, dan tabel `Alokasi Jam per Peran`.
   - **Project → Agile-EVM → Laporan A-EVM per Sprint:** Pantau `PV`, `EV`, `AC`, `SV`, `CV`, `SPI`, dan `CPI` kumulatif.
   - **Project → Agile-EVM → Rekap Kapasitas per Peran:** Pantau potensi *over-allocation* per peran.

---

## Memuat Data Demo (Opsional)

Modul ini menyediakan pemuat data demo (`agile.evm.demo`) yang membaca file CSV di folder `demo_data/` untuk membuat proyek **`[DEMO] Core Banking Microservices`** (4 Sprint beserta peran, pengguna, task, alokasi, dan timesheet).

Jalankan melalui Odoo shell (contoh menggunakan Docker Compose):

```powershell
echo "print(env['agile.evm.demo'].load_demo()); env.cr.commit()" | docker compose run --rm -T web odoo shell -d <nama_database>
```

> Untuk menggunakan data proyek Anda sendiri lewat mekanisme loader ini, ganti isi file CSV pada folder `demo_data/` sesuai format kolom yang ada.

---

## Pengujian

Unit test berada di `tests/test_agile_evm.py` (tagged `post_install`, `-at_install`) yang menguji:
- Keberadaan akun analitik proyek (`U-01`)
- Konversi *Story Points* ke `allocated_hours` (`U-03`)
- Tarif peran & sinkronisasi ke karyawan (`U-04`)
- Validasi task & timesheet (assignee kosong, kode task ganda, jam negatif)
- Perhitungan PV, EV, AC sesuai Tabel 6 paper (`U-07`, `U-08`) dan laporan SPI/CPI per Sprint (`U-09`, `U-10`)
- Eksklusi task yang diarsipkan dari laporan
- Deteksi *over-allocation* pada rekap kapasitas
- Kecocokan hasil dataset demo dengan perhitungan manual dari CSV

Contoh menjalankan test di Odoo:

```bash
odoo -d <nama_database> -u agile_evm --test-enable --test-tags /agile_evm --stop-after-init
```
