"""Donde estan los archivos de `assets` segun como se este ejecutando la app.

Corriendo desde el codigo, `assets` esta al lado de main.py. Empaquetada con
PyInstaller, el contenido se descomprime en una carpeta temporal cuya ruta llega
en `sys._MEIPASS`, y un `Path(__file__).parent.parent` apuntaria a un sitio que
no existe: la ventana saldria sin icono y el dashboard en blanco.

Los datos del usuario (base y copias) NO pasan por aqui: viven en carpetas suyas
definidas en config.py, que es lo que hay que hacer con lo que se escribe — el
ejecutable instalado en Archivos de programa no tiene permiso de escritura.
"""

import sys
from pathlib import Path


def raiz_recursos() -> Path:
    """Carpeta donde viven los archivos de solo lectura de la aplicacion."""
    empaquetada = getattr(sys, "_MEIPASS", None)
    if empaquetada:
        return Path(empaquetada)
    return Path(__file__).resolve().parent.parent


def ruta_recurso(*partes: str) -> Path:
    """Ruta a un archivo de `assets`, por ejemplo ruta_recurso("assets", "icono.ico")."""
    return raiz_recursos().joinpath(*partes)
