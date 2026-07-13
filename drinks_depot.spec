# drinks_depot.spec
# -*- mode: python ; coding: utf-8 -*-
import os

block_cipher = None
ICON_PATH = 'assets/icon.ico' if os.path.exists('assets/icon.ico') else None

a = Analysis(
    ['launcher.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('templates', 'templates'),
        ('static', 'static'),
    ],
    hiddenimports=[
        'flask', 'flask_sqlalchemy', 'flask_apscheduler',
        'sqlalchemy', 'sqlalchemy.dialects.sqlite',
        'sqlalchemy.sql.default_comparator',
        'apscheduler', 'apscheduler.schedulers.background',
        'apscheduler.triggers.interval',
        'apscheduler.jobstores.sqlalchemy',
        'apscheduler.executors.pool',
        'waitress', 'waitress.server', 'waitress.task',
        'werkzeug', 'werkzeug.serving',
        'jinja2', 'jinja2.ext',
        'openpyxl', 'openpyxl.styles', 'openpyxl.workbook',
        'email', 'email.mime', 'email.mime.text',
        'models', 'notifications', 'error_handler',
        'backup_manager', 'export_manager', 'app',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'matplotlib', 'numpy', 'pandas', 'PIL',
        'scipy', 'PyQt5', 'PyQt6', 'tornado',
        'IPython', 'notebook', 'test',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name='DrinksDepot',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon=ICON_PATH,
)

coll = COLLECT(
    exe, a.binaries, a.zipfiles, a.datas,
    strip=False, upx=False,
    name='DrinksDepot',
)