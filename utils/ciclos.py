"""Cual de los ciclos de mercancia de un vendedor es el que manda.

Un vendedor puede tener varios ciclos dentro del mismo mes (ver
`etiquetas_de_ciclos` en utils/fechas.py y el ajuste "permitir varios ciclos por
mes"). Cuando eso pasa, cualquier consulta que resuelva con `.first()` devuelve
un ciclo arbitrario, y basta con que sea el equivocado para que una venta se
cargue al ciclo que no era o una pantalla muestre cifras de otro. Este modulo
centraliza la regla para que todas las pantallas elijan igual.
"""

import calendar
from datetime import date

from models.asignacion import Asignacion, EstadoAsignacion


def periodo_de(fecha: date) -> date:
    """El periodo al que pertenece una fecha: el primer dia de su mes."""
    return fecha.replace(day=1)


def periodo_siguiente(periodo: date) -> date:
    if periodo.month == 12:
        return periodo.replace(year=periodo.year + 1, month=1)
    return periodo.replace(month=periodo.month + 1)


def dias_hasta_fin_de_mes(hoy: date | None = None) -> int:
    """Cuantos dias faltan para que termine el mes. El ultimo dia devuelve 0."""
    hoy = hoy or date.today()
    return calendar.monthrange(hoy.year, hoy.month)[1] - hoy.day


def periodos_vigentes(hoy: date | None = None) -> list[date]:
    """Los periodos en los que puede vivir el ciclo activo de un vendedor.

    Normalmente basta el mes en curso, pero un ciclo puede abrirse por
    adelantado en los ultimos dias del mes (ver la ventana de anticipo en
    asignacion_controller): esa mercancia pertenece ya al mes siguiente y, si
    las consultas siguieran mirando solo el mes actual, el vendedor no podria
    ni venderla ni cerrarla hasta el dia 1.
    """
    actual = periodo_de(hoy or date.today())
    return [actual, periodo_siguiente(actual)]


def asignacion_vigente(consulta):
    """El ciclo que manda: el que sigue abierto y, si ya estan todos cerrados, el
    mas reciente.

    `consulta` es un Query de Asignacion ya filtrado (por empleado, por periodo,
    o como haga falta). Se ordena aqui para no depender del orden que traiga.
    """
    asignaciones = consulta.order_by(Asignacion.id.desc()).all()
    if not asignaciones:
        return None
    abiertas = [a for a in asignaciones if a.estado == EstadoAsignacion.ABIERTA]
    return abiertas[0] if abiertas else asignaciones[0]
