"""Cuaderno donde la aplicacion apunta lo que hace y lo que le falla.

Empaquetada con `console=False`, Stith no tiene a donde escribir: un error dentro
de un slot de Qt se pierde sin dejar rastro y quien la usa solo ve que "no pasa
nada". Eso fue exactamente lo que escondio el fallo de impresion durante meses.

El archivo vive junto a la base, en la carpeta de datos del usuario, porque la
carpeta del ejecutable (Archivos de programa) es de solo lectura.
"""

import logging
import sys
from logging.handlers import RotatingFileHandler

from config import DATA_DIR

RUTA_REGISTRO = DATA_DIR / "registro.log"

# Un megabyte por archivo y dos de respaldo: suficiente para reconstruir lo que
# paso ayer sin que el registro crezca sin limite en un equipo que nadie limpia.
_TAMANO_MAXIMO = 1024 * 1024
_RESPALDOS = 2

_configurado = False


def configurar() -> None:
    """Deja el registro listo. Se puede llamar varias veces sin duplicar lineas."""
    global _configurado
    if _configurado:
        return

    formato = logging.Formatter(
        "%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    raiz = logging.getLogger()
    raiz.setLevel(logging.INFO)

    try:
        archivo = RotatingFileHandler(
            RUTA_REGISTRO,
            maxBytes=_TAMANO_MAXIMO,
            backupCount=_RESPALDOS,
            encoding="utf-8",
        )
        archivo.setFormatter(formato)
        raiz.addHandler(archivo)
    except OSError:
        # Sin registro se puede trabajar; sin aplicacion no. Si la carpeta de
        # datos no deja escribir, seguimos adelante con la consola y ya esta.
        pass

    consola = logging.StreamHandler(sys.stderr)
    consola.setFormatter(formato)
    raiz.addHandler(consola)

    _configurado = True


def instalar_captura_de_errores() -> None:
    """Manda al registro cualquier excepcion que nadie haya atrapado.

    PySide6 enruta por aqui los errores que revientan dentro de un slot, que es
    donde mas duele perderlos: son los que dejan un boton sin hacer nada.
    """
    anterior = sys.excepthook

    def _apuntar(tipo, valor, rastro):
        logging.getLogger("stith").critical(
            "Error no atrapado", exc_info=(tipo, valor, rastro)
        )
        anterior(tipo, valor, rastro)

    sys.excepthook = _apuntar
