"""Cuaderno donde la aplicacion apunta lo que hace y lo que le falla.

Empaquetada con `console=False`, DM no tiene a donde escribir: un error dentro
de un slot de Qt se pierde sin dejar rastro y quien la usa solo ve que "no pasa
nada". Eso fue exactamente lo que escondio el fallo de impresion durante meses.

El archivo vive junto a la base, en la carpeta de datos del usuario, porque la
carpeta del ejecutable (Archivos de programa) es de solo lectura.
"""

import faulthandler
import logging
import sys
from logging.handlers import RotatingFileHandler

from config import DATA_DIR

RUTA_REGISTRO = DATA_DIR / "registro.log"
RUTA_FALLO_NATIVO = DATA_DIR / "fallo_nativo.log"

# Un megabyte por archivo y dos de respaldo: suficiente para reconstruir lo que
# paso ayer sin que el registro crezca sin limite en un equipo que nadie limpia.
_TAMANO_MAXIMO = 1024 * 1024
_RESPALDOS = 2

_configurado = False
_archivo_fallo_nativo = None          # abierto mientras viva el programa: faulthandler escribe ahi al morir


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
    _vigilar_fallos_nativos()
    anterior = sys.excepthook

    def _apuntar(tipo, valor, rastro):
        logging.getLogger("dm").critical(
            "Error no atrapado", exc_info=(tipo, valor, rastro)
        )
        anterior(tipo, valor, rastro)

    sys.excepthook = _apuntar


def _vigilar_fallos_nativos() -> None:
    """Si el programa se cae por un fallo de Qt o de una librería (sin excepción de Python), deja la traza.

    Un cierre así no pasa por `sys.excepthook` y antes no dejaba nada. `faulthandler` escribe en el
    archivo qué hilo y qué línea de Python estaban corriendo cuando murió; sirve para encontrar la causa.
    """
    global _archivo_fallo_nativo
    try:
        _archivo_fallo_nativo = open(RUTA_FALLO_NATIVO, "a", encoding="utf-8")  # noqa: SIM115 (se mantiene abierto)
        faulthandler.enable(file=_archivo_fallo_nativo, all_threads=True)
    except (OSError, RuntimeError):
        _archivo_fallo_nativo = None           # sin carpeta escribible se sigue sin esta ayuda
