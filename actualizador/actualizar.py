"""Actualizador de DM: reemplaza el programa instalado por una version nueva
sin pasar por el instalador completo, y sin tocar la base de datos ni las
copias de seguridad (esas viven fuera de la carpeta de instalacion, en
AppData/Documents — ver config.py).

Este script NO se ejecuta suelto: se compila con `actualizador.spec` a un
unico .exe que ya lleva adentro los archivos nuevos de DM (ver
scripts/empaquetar.py, paso `construir_actualizador`). Al abrirlo:

    1. cierra DM si esta abierto,
    2. copia los archivos nuevos sobre la carpeta donde este instalado,
    3. vuelve a abrir DM.

Se pide para el (usa `uac_admin=True` en el spec) porque DM normalmente queda
en Archivos de programa, donde solo un administrador puede escribir.
"""

from __future__ import annotations

import ctypes
import os
import shutil
import subprocess
import sys
import time
import winreg
from pathlib import Path

APP_ID = "{2F9A6C31-8E4B-4D57-B1A0-7C5D9E2F1A88}"
NOMBRE_EXE = "DM.exe"
CARPETA_EMBEBIDA = "DM_nuevo"


def _avisar(mensaje: str, *, es_error: bool = False) -> None:
    icono = 0x10 if es_error else 0x40  # MB_ICONERROR / MB_ICONINFORMATION
    ctypes.windll.user32.MessageBoxW(0, mensaje, "Actualizar DM", icono)


def _ruta_instalada() -> Path | None:
    """Busca donde quedo instalado DM. La entrada de desinstalacion que deja
    Inno Setup es la fuente mas confiable: funciona aunque se haya instalado
    en otra carpeta o sin permisos de administrador."""
    combinaciones = (
        (winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_64KEY),
        (winreg.HKEY_LOCAL_MACHINE, 0),
        (winreg.HKEY_CURRENT_USER, 0),
    )
    for hive, vista in combinaciones:
        try:
            with winreg.OpenKey(
                hive,
                rf"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\{APP_ID}_is1",
                0, winreg.KEY_READ | vista,
            ) as clave:
                ruta, _ = winreg.QueryValueEx(clave, "InstallLocation")
                if ruta and (Path(ruta) / NOMBRE_EXE).exists():
                    return Path(ruta)
        except OSError:
            continue

    # Respaldo por si la entrada del registro no aparece (instalacion vieja
    # o hecha a mano): las rutas donde Inno Setup suele dejarla.
    for candidata in (
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "DM",
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "DM",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "DM",
    ):
        if (candidata / NOMBRE_EXE).exists():
            return candidata
    return None


def _cerrar_dm() -> None:
    subprocess.run(["taskkill", "/IM", NOMBRE_EXE, "/F"], capture_output=True)
    time.sleep(1)  # le da tiempo a Windows a soltar los archivos del proceso


def _carpeta_de_origen() -> Path:
    """Donde estan los archivos NUEVOS de DM: empaquetados dentro del propio
    .exe (PyInstaller los deja en `sys._MEIPASS`); en modo desarrollo, en
    `dist/DM`, para poder probar el actualizador sin compilarlo."""
    base = Path(getattr(sys, "_MEIPASS", ""))
    if base and (base / CARPETA_EMBEBIDA).exists():
        return base / CARPETA_EMBEBIDA
    return Path(__file__).resolve().parent.parent / "dist" / "DM"


def main() -> int:
    origen = _carpeta_de_origen()
    if not (origen / NOMBRE_EXE).exists():
        _avisar(
            "Este archivo de actualización parece dañado o incompleto: "
            "no encontré los archivos nuevos de DM adentro.",
            es_error=True,
        )
        return 1

    destino = _ruta_instalada()
    if destino is None:
        _avisar(
            "No encontré DM instalado en este computador.\n\n"
            "Instala DM primero con el instalador normal (DMInstalador-*.exe) "
            "y después vuelve a abrir este actualizador.",
            es_error=True,
        )
        return 1

    _cerrar_dm()

    try:
        for item in origen.iterdir():
            objetivo = destino / item.name
            if item.is_dir():
                shutil.rmtree(objetivo, ignore_errors=True)
                shutil.copytree(item, objetivo)
            else:
                shutil.copy2(item, objetivo)
    except OSError as e:
        _avisar(
            f"No se pudo actualizar DM: {e}\n\n"
            "Puede que un archivo haya quedado abierto. Cierra DM del todo "
            "(revisa el Administrador de tareas) y vuelve a intentarlo.",
            es_error=True,
        )
        return 1

    try:
        subprocess.Popen([str(destino / NOMBRE_EXE)])
    except OSError:
        pass  # la actualizacion ya quedo hecha; que lo abra a mano si esto falla

    _avisar("DM se actualizó correctamente y ya vuelve a abrirse.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
