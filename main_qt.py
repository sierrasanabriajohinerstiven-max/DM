"""Punto de entrada de DM (interfaz nativa).

Convive con `main.py` (la app vieja, web dentro de Chromium) mientras se
termina la reconstrucción. Hace los mismos pasos de arranque y en el mismo
orden — lo único distinto es que al final abre la ventana nativa.
"""

import logging
import sys

from database.db import init_db
from utils import registro

log = logging.getLogger("stith")


def main() -> None:
    # Lo primero: a partir de aquí cualquier fallo queda escrito. La app se
    # empaqueta sin consola; sin esto los errores se pierden y solo se ve un
    # botón que no hace nada.
    registro.configurar()
    registro.instalar_captura_de_errores()
    log.info("Iniciando DM (interfaz nativa). Registro en %s", registro.RUTA_REGISTRO)

    init_db()

    # No hay login: Stith es de uso propio, un solo computador, una sola persona.
    # No se siembra ninguna cuenta de acceso.

    # Solo siembra si la base todavía no tiene ni un producto. En una base ya en
    # uso no hace nada.
    try:
        from controllers.inventario_semilla import asegurar_inventario_semilla

        creados = asegurar_inventario_semilla()
        if creados:
            log.info("Inventario inicial sembrado: %d productos.", creados)
    except Exception:  # noqa: BLE001
        log.exception("No se pudo sembrar el inventario inicial")

    # Una copia por día, apenas se abre el programa: así el respaldo no depende
    # de que alguien se acuerde de hacerlo. Si falla no se interrumpe el
    # arranque: sin base no se puede trabajar, sin copia de hoy sí.
    try:
        from controllers.backup_controller import BackupController

        BackupController().crear_automatica_del_dia()
    except Exception:  # noqa: BLE001
        log.exception("No se pudo crear la copia de seguridad automática")

    from interfaz.app import arrancar

    sys.exit(arrancar())


if __name__ == "__main__":
    main()
