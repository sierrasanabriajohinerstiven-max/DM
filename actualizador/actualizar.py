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


# Donde se aparta lo viejo mientras se copia lo nuevo. Vive dentro de la propia
# instalacion para que mover cosas ahi sea un simple renombrado (mismo volumen).
CARPETA_RESPALDO = ".dm_respaldo_actualizacion"


def _quitar(ruta: Path) -> None:
    if ruta.is_dir() and not ruta.is_symlink():
        shutil.rmtree(ruta)
    elif ruta.exists() or ruta.is_symlink():
        ruta.unlink()


def aplicar_actualizacion(origen: Path, destino: Path) -> None:
    """Pone los archivos de `origen` en `destino` y, si algo falla, deja `destino`
    exactamente como estaba (vuelve a lanzar el error).

    Antes se borraba lo viejo y se copiaba lo nuevo: un disco lleno, un antivirus
    o un archivo bloqueado a mitad de la copia dejaban DM sin `_internal` y sin
    poder abrir. Ahora lo viejo se APARTA (un renombrado) y solo se descarta
    cuando todo lo nuevo ya esta puesto. Lo que no viene en el paquete (por
    ejemplo el desinstalador de Inno Setup) no se toca."""
    respaldo = destino / CARPETA_RESPALDO
    if respaldo.exists():          # resto de un intento anterior que se interrumpio
        shutil.rmtree(respaldo, ignore_errors=True)
    respaldo.mkdir(parents=True, exist_ok=True)

    # Por cada elemento del paquete se anota que se llego a hacer de verdad: la
    # marcha atras solo debe quitar lo que SE puso y devolver lo que SE aparto.
    # (Si apartar lo viejo falla, lo viejo sigue en su sitio y no hay nada que quitar.)
    pasos: list[dict] = []
    try:
        for item in origen.iterdir():
            objetivo = destino / item.name
            paso = {"nombre": item.name, "apartado": False, "copiando": False}
            pasos.append(paso)
            if objetivo.exists():
                os.replace(objetivo, respaldo / item.name)      # apartar lo viejo
                paso["apartado"] = True
            paso["copiando"] = True
            if item.is_dir():
                shutil.copytree(item, objetivo)
            else:
                shutil.copy2(item, objetivo)
    except BaseException:
        # Marcha atras: fuera lo nuevo (a medias o completo), de vuelta lo viejo.
        # Si ni esto se puede, lo apartado NO se borra: es la unica copia del
        # programa viejo y se deja en CARPETA_RESPALDO para recuperarla a mano.
        for paso in reversed(pasos):
            objetivo = destino / paso["nombre"]
            if paso["copiando"]:
                _quitar(objetivo)
            if paso["apartado"]:
                os.replace(respaldo / paso["nombre"], objetivo)
        shutil.rmtree(respaldo, ignore_errors=True)
        raise
    shutil.rmtree(respaldo, ignore_errors=True)


def _abrir_dm(destino: Path) -> None:
    try:
        subprocess.Popen([str(destino / NOMBRE_EXE)])
    except OSError:
        pass  # que lo abra a mano si esto falla


def main() -> int:
    origen = _carpeta_de_origen()
    if not (origen / NOMBRE_EXE).exists():
        _avisar(
            "Este archivo de actualización parece dañado o incompleto: "
            "no encontré los archivos nuevos de DM adentro. No se cambió nada.",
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
        aplicar_actualizacion(origen, destino)
    except OSError as e:
        _avisar(
            f"No se pudo actualizar DM: {e}\n\n"
            "El programa quedó como estaba y tus datos no se tocaron. Puede que un "
            "archivo haya quedado abierto: cierra DM del todo (revisa el "
            "Administrador de tareas) y vuelve a intentarlo.",
            es_error=True,
        )
        _abrir_dm(destino)      # sigue instalada la version de antes: que pueda trabajar
        return 1

    _abrir_dm(destino)
    _avisar("DM se actualizó correctamente y ya vuelve a abrirse.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
