"""Empaqueta DM: ejecutable, instalador, actualizador y (si se pide) un ZIP.

    python scripts\\empaquetar.py                  -> ejecutable + instalador + actualizador
    python scripts\\empaquetar.py --solo-exe        -> solo el ejecutable
    python scripts\\empaquetar.py --solo-actualizador -> ejecutable + actualizador, sin instalador
    python scripts\\empaquetar.py --zip             -> ademas, un ZIP cifrado del instalador

El actualizador (`DM_Actualizar-X.Y.Z.exe`) es para cuando ya hay una version
instalada y solo cambio: lleva adentro los archivos nuevos y, al abrirse, los
copia sobre la instalacion existente sin tocar la base de datos ni las copias
de seguridad. Para una maquina nueva sigue haciendo falta el instalador normal.

La version sale de `config.VERSION` (una sola vez, ahi) y se usa para nombrar
el instalador y el actualizador. Subirla antes de empaquetar una version nueva.

La contrasena del ZIP NO esta escrita aqui a proposito. Se toma de la variable
de entorno DM_ZIP_PASSWORD y, si no esta, se pide por teclado sin mostrarla.
Dejarla en el codigo la habria metido en el repositorio para siempre, y en el
historial de git no se puede borrar de verdad.
"""

import os
import re
import shutil
import subprocess
import sys
from getpass import getpass
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DIST = RAIZ / "dist"
APP = DIST / "DM"
PYTHON = RAIZ / "venv" / "Scripts" / "python.exe"

# Inno Setup se instala en Archivos de programa o, si se instalo "solo para mi"
# (que es lo que hace winget por defecto), dentro del perfil del usuario.
RUTAS_ISCC = [
    Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Inno Setup 6" / "ISCC.exe",
    Path(os.environ.get("ProgramFiles(x86)", "")) / "Inno Setup 6" / "ISCC.exe",
    Path(os.environ.get("ProgramFiles", "")) / "Inno Setup 6" / "ISCC.exe",
]


def paso(texto: str) -> None:
    print(f"\n=== {texto} ===")


def leer_version() -> str:
    """Lee config.VERSION sin importar el modulo (evita arrastrar PySide6 y
    demas dependencias pesadas solo para empaquetar)."""
    texto = (RAIZ / "config.py").read_text(encoding="utf-8")
    m = re.search(r'^VERSION\s*=\s*"([^"]+)"', texto, re.MULTILINE)
    if not m:
        raise SystemExit("No encontré VERSION en config.py")
    return m.group(1)


def borrar_dist() -> None:
    """Borra la carpeta dist, incluso con carpetas marcadas como solo lectura.

    Dentro del Escritorio sincronizado con OneDrive las carpetas quedan con ese atributo y
    `rmtree` no puede borrarlas: antes el error se ignoraba, quedaba una `dist` a medias y la
    compilación fallaba después sin explicar por qué.
    """
    import stat

    def quitar_solo_lectura_y_reintentar(funcion, ruta, _error):
        os.chmod(ruta, stat.S_IWRITE)
        funcion(ruta)

    shutil.rmtree(DIST, onexc=quitar_solo_lectura_y_reintentar)
    if DIST.exists():
        raise SystemExit(f"No pude borrar {DIST}: cierra lo que la tenga abierta (Explorador, DM.exe) y reintenta.")


def construir_ejecutable() -> None:
    paso("Compilando el ejecutable con PyInstaller")
    # --noconfirm para que no pregunte al sobrescribir una compilacion anterior.
    subprocess.run(
        [str(PYTHON), "-m", "PyInstaller", "DM.spec", "--noconfirm"],
        cwd=RAIZ,
        check=True,
    )
    if not (APP / "DM.exe").exists():
        raise SystemExit("PyInstaller termino pero no aparecio dist\\DM\\DM.exe")
    print(f"Listo: {APP / 'DM.exe'}")


def buscar_iscc() -> Path | None:
    for ruta in RUTAS_ISCC:
        if ruta.exists():
            return ruta
    return None


def construir_instalador(version: str) -> Path | None:
    paso("Generando el instalador con Inno Setup")
    iscc = buscar_iscc()
    if iscc is None:
        print(
            "Inno Setup no esta instalado, asi que solo queda el ejecutable.\n"
            "Para instalarlo:  winget install --id JRSoftware.InnoSetup -e"
        )
        return None

    subprocess.run(
        [str(iscc), f"/DVersionApp={version}", str(RAIZ / "instalador" / "dm.iss")],
        check=True,
    )
    instaladores = sorted(DIST.glob("DMInstalador-*.exe"))
    if not instaladores:
        raise SystemExit("Inno Setup termino pero no aparecio el instalador")
    print(f"Listo: {instaladores[-1]}")

    # El instalador no esta firmado, asi que Windows avisa de "editor
    # desconocido" antes de dejarlo abrir. Ese aviso llega antes que cualquier
    # cosa que pueda decir el propio instalador, asi que la explicacion tiene
    # que viajar fuera, en un archivo aparte que se entrega junto a el.
    leeme = RAIZ / "instalador" / "LEEME-ANTES-DE-INSTALAR.txt"
    if leeme.exists():
        shutil.copy2(leeme, DIST / leeme.name)
        print(f"Listo: {DIST / leeme.name}")

    return instaladores[-1]


def construir_actualizador(version: str) -> Path | None:
    paso("Generando el actualizador (para instalaciones ya existentes)")
    subprocess.run(
        [str(PYTHON), "-m", "PyInstaller", "actualizador/actualizador.spec", "--noconfirm"],
        cwd=RAIZ,
        check=True,
    )
    esperado = DIST / f"DM_Actualizar-{version}.exe"
    if not esperado.exists():
        raise SystemExit(f"PyInstaller termino pero no aparecio {esperado}")
    print(f"Listo: {esperado}")
    return esperado


def comprimir_cifrado(objetivo: Path) -> None:
    paso("Comprimiendo en un ZIP cifrado")
    try:
        import pyzipper
    except ImportError as e:
        raise SystemExit(
            "Falta la libreria pyzipper. Instalala con:\n"
            "  venv\\Scripts\\python -m pip install pyzipper"
        ) from e

    clave = os.environ.get("DM_ZIP_PASSWORD") or getpass(
        "Contrasena para el ZIP (no se muestra): "
    )
    if not clave:
        raise SystemExit("Sin contrasena no se cifra nada.")

    destino = DIST / f"{objetivo.stem}.zip"
    with pyzipper.AESZipFile(
        destino, "w", compression=pyzipper.ZIP_DEFLATED, encryption=pyzipper.WZ_AES
    ) as z:
        z.setpassword(clave.encode())
        if objetivo.is_dir():
            for archivo in objetivo.rglob("*"):
                if archivo.is_file():
                    z.write(archivo, archivo.relative_to(objetivo.parent))
        else:
            z.write(objetivo, objetivo.name)

    print(f"Listo: {destino}")
    print("Para abrirlo hace falta la contrasena (7-Zip, WinRAR o el Explorador).")


def main() -> None:
    if not PYTHON.exists():
        raise SystemExit(f"No encuentro el Python del entorno en {PYTHON}")

    solo_exe = "--solo-exe" in sys.argv
    solo_actualizador = "--solo-actualizador" in sys.argv
    con_zip = "--zip" in sys.argv
    version = leer_version()
    print(f"Versión: {version}")

    if DIST.exists():
        paso("Limpiando compilaciones anteriores")
        borrar_dist()

    construir_ejecutable()

    instalador = None
    actualizador = None
    if not solo_exe:
        actualizador = construir_actualizador(version)
        if not solo_actualizador:
            instalador = construir_instalador(version)

    if con_zip and instalador:
        comprimir_cifrado(instalador)

    paso("Terminado")
    print(f"Resultados en {DIST}")
    if instalador:
        print(f"  Instalador (para una maquina nueva):    {instalador.name}")
    if actualizador:
        print(f"  Actualizador (para una ya instalada):   {actualizador.name}")


if __name__ == "__main__":
    main()
