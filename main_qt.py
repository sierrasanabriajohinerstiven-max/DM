"""Punto de entrada de DM (interfaz nativa).

Prepara los datos (copia del día, esquema, inventario inicial) y abre la ventana.
"""

import logging
import sys

from controllers.arranque import preparar_datos
from utils import registro, temporales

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

    # Los PDF de vista previa de versiones anteriores quedaban en la carpeta temporal
    # del sistema con datos de clientes; se limpian (ver utils/temporales.py).
    try:
        borrados = temporales.barrer_restos_antiguos()
        if borrados:
            log.info("Se borraron %d PDF temporales de versiones anteriores.", borrados)
    except Exception:  # noqa: BLE001
        log.exception("No se pudo limpiar la carpeta temporal")

    from interfaz.app import arrancar

    sys.exit(arrancar())


if __name__ == "__main__":
    main()
