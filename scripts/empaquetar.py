"""Empaqueta Stith: ejecutable, instalador y (si se pide) un ZIP cifrado.

    python scripts\\empaquetar.py              -> ejecutable + instalador
    python scripts\\empaquetar.py --zip        -> ademas, un ZIP cifrado
    python scripts\\empaquetar.py --solo-exe   -> solo el ejecutable

La contrasena del ZIP NO esta escrita aqui a proposito. Se toma de la variable
de entorno STITH_ZIP_PASSWORD y, si no esta, se pide por teclado sin mostrarla.
Dejarla en el codigo la habria metido en el repositorio para siempre, y en el
historial de git no se puede borrar de verdad.
"""

import os
import shutil
import subprocess
import sys
from getpass import getpass
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DIST = RAIZ / "dist"
APP = DIST / "Stith"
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


def construir_ejecutable() -> None:
    paso("Compilando el ejecutable con PyInstaller")
    # --noconfirm para que no pregunte al sobrescribir una compilacion anterior.
    subprocess.run(
        [str(PYTHON), "-m", "PyInstaller", "Stith.spec", "--noconfirm"],
        cwd=RAIZ,
        check=True,
    )
    if not (APP / "Stith.exe").exists():
        raise SystemExit("PyInstaller termino pero no aparecio dist\\Stith\\Stith.exe")
    print(f"Listo: {APP / 'Stith.exe'}")


def buscar_iscc() -> Path | None:
    for ruta in RUTAS_ISCC:
        if ruta.exists():
            return ruta
    return None


def construir_instalador() -> Path | None:
    paso("Generando el instalador con Inno Setup")
    iscc = buscar_iscc()
    if iscc is None:
        print(
            "Inno Setup no esta instalado, asi que solo queda el ejecutable.\n"
            "Para instalarlo:  winget install --id JRSoftware.InnoSetup -e"
        )
        return None

    subprocess.run([str(iscc), str(RAIZ / "instalador" / "stith.iss")], check=True)
    instaladores = sorted(DIST.glob("StithInstalador-*.exe"))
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


def comprimir_cifrado(objetivo: Path) -> None:
    paso("Comprimiendo en un ZIP cifrado")
    try:
        import pyzipper
    except ImportError:
        raise SystemExit(
            "Falta la libreria pyzipper. Instalala con:\n"
            "  venv\\Scripts\\python -m pip install pyzipper"
        )

    clave = os.environ.get("STITH_ZIP_PASSWORD") or getpass(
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
    con_zip = "--zip" in sys.argv

    if DIST.exists():
        paso("Limpiando compilaciones anteriores")
        shutil.rmtree(DIST, ignore_errors=True)

    construir_ejecutable()

    instalador = None
    if not solo_exe:
        instalador = construir_instalador()

    if con_zip:
        comprimir_cifrado(instalador if instalador else APP)

    paso("Terminado")
    print(f"Resultados en {DIST}")


if __name__ == "__main__":
    main()
