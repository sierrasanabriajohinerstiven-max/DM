# Receta de PyInstaller para el ACTUALIZADOR de DM: un unico .exe que lleva
# adentro los archivos nuevos de la app (todo `dist\DM`, ya compilado) y, al
# abrirse, los copia sobre la instalacion existente. Ver actualizar.py.
#
# Requiere que `dist\DM` ya exista (scripts/empaquetar.py compila primero
# DM.spec y despues este). Se compila con:
#
#   venv\Scripts\pyinstaller actualizador\actualizador.spec --noconfirm
#
# o mejor, con:  venv\Scripts\python scripts\empaquetar.py

import re
from pathlib import Path

RAIZ = Path.cwd()
DM_COMPILADO = RAIZ / "dist" / "DM"

if not (DM_COMPILADO / "DM.exe").exists():
    raise SystemExit(
        "No encuentro dist\\DM\\DM.exe: primero hay que compilar DM.spec."
    )

_texto_config = (RAIZ / "config.py").read_text(encoding="utf-8")
_version = re.search(r'^VERSION\s*=\s*"([^"]+)"', _texto_config, re.MULTILINE)
if not _version:
    raise SystemExit("No encontré VERSION en config.py")
VERSION = _version.group(1)

a = Analysis(
    ["actualizar.py"],
    pathex=[str(RAIZ)],
    binaries=[],
    # Todo el DM ya compilado viaja embebido, bajo la carpeta "DM_nuevo".
    datas=[(str(DM_COMPILADO), "DM_nuevo")],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["scipy", "numpy", "PIL", "matplotlib", "tkinter", "pytest"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name=f"DM_Actualizar-{VERSION}",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(RAIZ / "assets" / "icono.ico"),
    # DM normalmente queda en Archivos de programa: sin pedir permisos de
    # administrador, la copia de archivos fallaria a medias.
    uac_admin=True,
)
