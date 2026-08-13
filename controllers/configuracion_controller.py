"""Ajustes del negocio que se cambian desde la aplicacion.

config.py deja de ser la fuente de estos valores y pasa a ser solo el punto de
partida: lo que se usa mientras nadie los haya tocado.
"""

from config import DIAS_PLAZO_FIADO
from database.db import SessionLocal
from models.configuracion import (
    CLAVE_DIAS_ANTICIPO_CICLO,
    CLAVE_DIAS_PLAZO_FIADO,
    CLAVE_VARIOS_CICLOS_MES,
    guardar,
    obtener_booleano,
    obtener_entero,
)

# Un plazo de cero seria una deuda vencida desde el momento de fiarla, y mas de un
# año no es un fiado de ruta sino otra cosa.
PLAZO_MINIMO = 1
PLAZO_MAXIMO = 365

# Apagado de arranque: un ciclo de mercancia por mes es como la aplicacion se ha
# comportado siempre, y activarlo solo debe pasar porque alguien lo decida.
VARIOS_CICLOS_POR_DEFECTO = False

# Dias antes de fin de mes en los que, si el vendedor ya cerro ruta, la mercancia
# que se le entregue cuenta para el mes siguiente. Existe porque el ultimo dia del
# mes puede caer en fin de semana o festivo y la ruta se cierra antes: sin esta
# ventana habria que esperar al dia 1 para volver a entregarle.
DIAS_ANTICIPO_POR_DEFECTO = 5
# Cero desactiva la ventana. Mas de la mitad de un mes corto dejaria de ser un
# anticipo de fin de mes para volverse otra cosa.
ANTICIPO_MINIMO = 0
ANTICIPO_MAXIMO = 15


def dias_plazo_fiado(session) -> int:
    """Dias que tiene un cliente para pagar. Recibe la sesion abierta para que
    quien lo consulta lo lea dentro de su misma transaccion."""
    return obtener_entero(session, CLAVE_DIAS_PLAZO_FIADO, DIAS_PLAZO_FIADO)


def permitir_varios_ciclos_mes(session) -> bool:
    """Si un vendedor puede volver a recibir mercancia en el mismo mes despues de
    haber cerrado ruta, en vez de tener que esperar al mes siguiente."""
    return obtener_booleano(session, CLAVE_VARIOS_CICLOS_MES, VARIOS_CICLOS_POR_DEFECTO)


def dias_anticipo_nuevo_ciclo(session) -> int:
    """Ventana de fin de mes en la que un ciclo nuevo ya cuenta para el mes que viene."""
    return obtener_entero(session, CLAVE_DIAS_ANTICIPO_CICLO, DIAS_ANTICIPO_POR_DEFECTO)


class ConfiguracionController:
    def obtener(self) -> dict:
        with SessionLocal() as session:
            return {
                "dias_plazo_fiado": dias_plazo_fiado(session),
                "plazo_minimo": PLAZO_MINIMO,
                "plazo_maximo": PLAZO_MAXIMO,
                "plazo_por_defecto": DIAS_PLAZO_FIADO,
                "permitir_varios_ciclos_mes": permitir_varios_ciclos_mes(session),
                "dias_anticipo_nuevo_ciclo": dias_anticipo_nuevo_ciclo(session),
                "anticipo_minimo": ANTICIPO_MINIMO,
                "anticipo_maximo": ANTICIPO_MAXIMO,
            }

    def guardar_permitir_varios_ciclos_mes(self, activo) -> dict:
        activo = bool(activo)
        with SessionLocal() as session:
            guardar(session, CLAVE_VARIOS_CICLOS_MES, "1" if activo else "0")
            session.commit()
        return {"ok": True, "permitir_varios_ciclos_mes": activo}

    def guardar_dias_anticipo_ciclo(self, dias) -> dict:
        try:
            dias = int(dias)
        except (TypeError, ValueError):
            return {"ok": False, "error": "El anticipo tiene que ser un número de días."}

        if not ANTICIPO_MINIMO <= dias <= ANTICIPO_MAXIMO:
            return {
                "ok": False,
                "error": f"El anticipo debe estar entre {ANTICIPO_MINIMO} y {ANTICIPO_MAXIMO} días.",
            }

        with SessionLocal() as session:
            guardar(session, CLAVE_DIAS_ANTICIPO_CICLO, dias)
            session.commit()

        return {"ok": True, "dias_anticipo_nuevo_ciclo": dias}

    def guardar_dias_plazo_fiado(self, dias) -> dict:
        try:
            dias = int(dias)
        except (TypeError, ValueError):
            return {"ok": False, "error": "El plazo tiene que ser un número de días."}

        if not PLAZO_MINIMO <= dias <= PLAZO_MAXIMO:
            return {
                "ok": False,
                "error": f"El plazo debe estar entre {PLAZO_MINIMO} y {PLAZO_MAXIMO} días.",
            }

        with SessionLocal() as session:
            guardar(session, CLAVE_DIAS_PLAZO_FIADO, dias)
            session.commit()

        return {"ok": True, "dias_plazo_fiado": dias}
