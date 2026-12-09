{
    'name': 'Agile EVM',
    'version': '19.0.1.0.0',
    'category': 'Services/Project',
    'summary': 'Hybrid Agile-EVM: Story Points, Timesheet, dan Analytic Cost menjadi PV, EV, AC, SPI, CPI per Sprint',
    'description': """
Implementasi paper "Bridging Agile Flexibility and ERP Governance: A Hybrid A-EVM Framework
Implemented in Odoo 19 Project".

* Story Points -> Allocated Hours (1 SP = 8 jam)                 [Tabel 2]
* Role = Job Position (jabatan) + tarif peran + kapasitas        [multi-role costing]
* Alokasi jam per peran pada task -> BAC / PV                    [Tabel 2]
* AC = jam timesheet x tarif per jam karyawan (Analytic Account) [Tabel 2]
* EV = anggaran task berstatus Done (aturan 0/100)               [Tabel 2]
* SPI = EV/PV, CPI = EV/AC, kumulatif sampai akhir Sprint ke-n   [Tabel 8]
* Rekap kapasitas jam alokasi vs jam tercatat per peran/Sprint   [pengganti Planning (Enterprise)]
""",
    'author': 'Kelompok 1 - Project Management',
    'license': 'LGPL-3',
    'depends': ['project', 'hr', 'hr_timesheet'],
    'data': [
        'security/agile_evm_security.xml',
        'security/ir.model.access.csv',
        'data/agile_evm_data.xml',
        'views/agile_evm_views.xml',
    ],
    'installable': True,
    'application': False,
}
