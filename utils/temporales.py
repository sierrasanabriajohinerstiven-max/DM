"""Archivos temporales de DM (PDF de la vista previa de facturas y recibos).

Antes cada vista previa dejaba `DM_Factura_0001.pdf` en la carpeta temporal del sistema
con el nombre predecible y para siempre: el nombre, la direccion, el telefono y lo que
compro un cliente quedaban en disco sin que nadie los borrara. Ahora:

  - todo va a UNA carpeta propia de esta ejecucion (mkdtemp: nombre impredecible y
    permisos solo del usuario en sistemas donde eso aplica),
  - los nombres se limpian (sin rutas ni caracteres raros),
  - la carpeta entera se borra al cerrar el programa,
  - y al abrir se barren los PDF que dejaron las versiones anteriores.
"""

from __future__ import annotations

import atexit
import logging
import re
import shutil
import tempfile
import time
from pathlib import Path

log = logging.getLogger("dm.temporales")

_carpeta: Path | None = None

# PDF sueltos que dejaban las versiones anteriores en la carpeta temporal del sistema.
_PATRON_VIEJO = "DM_*.pdf"
_EDAD_MINIMA_SEGUNDOS = 3600     # no tocar uno que se acaba de crear en otra ventana


def carpeta() -> Path:
    """La carpeta temporal privada de esta ejecucion (se crea la primera vez)."""
    global _carpeta
    if _carpeta is None or not _carpeta.exists():
        _carpeta = Path(tempfile.mkdtemp(prefix="DM_privado_"))
        atexit.register(limpiar)
    return _carpeta


def _nombre_seguro(nombre: str) -> str:
    base = re.sub(r"[^A-Za-z0-9._-]+", "_", str(nombre)).strip("._") or "documento"
    return base[:80]


def ruta_pdf(nombre: str) -> str:
    """Ruta de un PDF temporal para `nombre` (sin extension). Siempre dentro de la
    carpeta privada, sea cual sea el texto recibido."""
    return str(carpeta() / f"{_nombre_seguro(nombre)}.pdf")


def limpiar() -> None:
    """Borra la carpeta temporal de esta ejecucion."""
    global _carpeta
    if _carpeta is not None:
        shutil.rmtree(_carpeta, ignore_errors=True)
        _carpeta = None


def barrer_restos_antiguos() -> int:
    """Borra los `DM_*.pdf` que versiones anteriores dejaron en la carpeta temporal del
    sistema (con mas de una hora de antiguedad). Devuelve cuantos borro."""
    borrados = 0
    limite = time.time() - _EDAD_MINIMA_SEGUNDOS
    try:
        for archivo in Path(tempfile.gettempdir()).glob(_PATRON_VIEJO):
            try:
                if archivo.is_file() and archivo.stat().st_mtime < limite:
                    archivo.unlink()
                    borrados += 1
            except OSError:
                log.warning("No se pudo borrar el temporal viejo %s", archivo)
    except OSError:
        log.exception("No se pudo revisar la carpeta temporal")
    return borrados
