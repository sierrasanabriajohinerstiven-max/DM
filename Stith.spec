# Receta de PyInstaller para Stith.
#
# Se compila con:   venv\Scripts\pyinstaller Stith.spec --noconfirm
# o mejor con:      venv\Scripts\python scripts\empaquetar.py
#
# Notas del empaquetado:
#
# - `assets` viaja entero dentro del ejecutable. Las rutas se resuelven con
#   utils/recursos.py, que en modo empaquetado lee sys._MEIPASS.
# - La base de datos y las copias NO van aqui: viven en carpetas del usuario
#   (ver config.py). El ejecutable acaba en Archivos de programa, donde no se
#   puede escribir.
# - console=False para que no salga una ventana negra detras de la aplicacion.
# - Los modelos se importan por su nombre dentro de init_db(), asi que hay que
#   nombrarlos en hiddenimports: PyInstaller no los ve al analizar el codigo.

from pathlib import Path

RAIZ = Path.cwd()

modelos = [
    f"models.{m.stem}"
    for m in (RAIZ / "models").glob("*.py")
    if m.stem != "__init__"
]

a = Analysis(
    ["main.py"],
    pathex=[str(RAIZ)],
    binaries=[],
    datas=[("assets", "assets")],
    hiddenimports=modelos,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    # openpyxl arrastra medio scipy/numpy por dependencias opcionales que no se
    # usan; fuera pesan unos cuantos cientos de megas menos.
    excludes=["scipy", "numpy", "PIL", "matplotlib", "tkinter", "pytest"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Stith",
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
    # El icono del ejecutable: es lo que se ve en la barra de tareas y en el
    # acceso directo. Sin esto Windows pone el icono generico.
    icon="assets/icono.ico",
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="Stith",
)
