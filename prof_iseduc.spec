# -*- mode: python ; coding: utf-8 -*-
import os
import sys

try:
    ROOT = os.path.abspath(SPECPATH)
except NameError:
    ROOT = os.path.abspath(os.getcwd())
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from PyInstaller.utils.hooks import collect_all, collect_submodules

datas = []
binaries = []
hiddenimports = []

# Arquivos que o Streamlit executa/usa em tempo de execução e dados padrão dos PDFs
for rel in ("app", "config", "assets"):
    caminho = os.path.join(ROOT, rel)
    if os.path.isdir(caminho):
        datas.append((caminho, rel))

for pkg in ("streamlit", "playwright", "webview", "keyring", "altair", "pandas",
            "pyarrow", "tornado", "fastapi", "uvicorn", "pydantic", "sqlalchemy",
            "pdfplumber", "httpx", "requests"):
    try:
        d, b, h = collect_all(pkg)
        datas += d
        binaries += b
        hiddenimports += h
    except Exception:
        pass

for local_pkg in ("app", "core", "portal", "jobs", "persistence", "cli"):
    try:
        hiddenimports += collect_submodules(local_pkg)
    except Exception:
        pass
hiddenimports += [
    "app.main", "app.auth_ui", "app.bootloader", "app.cadastros",
    "app.dashboard", "app.estacao", "app.configuracoes", "app.assistente",
    "app.agenda", "desktop_shell",
]

a = Analysis(
    [os.path.join(ROOT, "desktop_shell.py")],
    pathex=[ROOT],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tests", "pytest", "tkinter"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="prof_iseduc",
    icon=os.path.join(ROOT, "assets", "prof_iseduc.ico"),
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="prof_iseduc",
)
