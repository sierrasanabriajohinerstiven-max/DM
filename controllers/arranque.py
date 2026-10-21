"""Pasos con los datos al abrir la aplicacion, en el orden que protege lo que ya hay.

Viven aqui y no en main_qt.py para poder probarlos sin abrir ninguna ventana.

El orden importa:
  1. COPIA de seguridad del dia, ANTES de tocar nada. Si la copia se tomara despues
     de actualizar el esquema, la primera apertura tras instalar una version nueva
     guardaria ya la base migrada; si la migracion saliera mal, no quedaria ninguna
     copia del estado de antes de actualizar (solo las de dias anteriores).
  2. Esquema: crear las tablas que falten y migrar las bases de versiones viejas.
  3. Inventario inicial, solo si la base no tiene ni un producto.

Los pasos 1 y 3 son ayudas: si fallan se anota el error y se sigue. El paso 2 no:
sin esquema no se puede trabajar y el error debe verse.
"""

import logging

log = logging.getLogger("dm")


def preparar_datos() -> dict:
    """Devuelve {'copia': resultado de la copia o None, 'semilla': productos creados}."""
    resultado = {"copia": None, "semilla": 0}

    try:
        from controllers.backup_controller import BackupController

        resultado["copia"] = BackupController().crear_automatica_del_dia()
    except Exception:  # noqa: BLE001
        log.exception("No se pudo crear la copia de seguridad automática")

    from database.db import init_db

    init_db()

    try:
        from controllers.inventario_semilla import asegurar_inventario_semilla

        resultado["semilla"] = asegurar_inventario_semilla() or 0
        if resultado["semilla"]:
            log.info("Inventario inicial sembrado: %d productos.", resultado["semilla"])
    except Exception:  # noqa: BLE001
        log.exception("No se pudo sembrar el inventario inicial")

    return resultado
