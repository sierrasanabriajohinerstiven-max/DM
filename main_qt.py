"""Punto de entrada de DM (interfaz nativa).

Prepara los datos (copia del día, esquema, inventario inicial) y abre la ventana.
"""

import logging
import sys

from controllers.arranque import preparar_datos
from utils import registro

log = logging.getLogger("dm")


def main() -> None:
    # Lo primero: a partir de aquí cualquier fallo queda escrito. La app se
    # empaqueta sin consola; sin esto los errores se pierden y solo se ve un
    # botón que no hace nada.
    registro.configurar()
    registro.instalar_captura_de_errores()
    log.info("Iniciando DM (interfaz nativa). Registro en %s", registro.RUTA_REGISTRO)

    # No hay login: DM es de uso propio, un solo computador, una sola persona.
    # Copia del día (antes de migrar), esquema e inventario inicial: ver el orden
    # y el porqué en controllers/arranque.py.
    preparar_datos()

    from interfaz.app import arrancar

    sys.exit(arrancar())


if __name__ == "__main__":
    main()
