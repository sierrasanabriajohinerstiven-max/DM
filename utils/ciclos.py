"""Cual de los ciclos de mercancia de un vendedor es el que manda.

Un vendedor puede tener varios ciclos dentro del mismo mes (ver
`etiquetas_de_ciclos` en utils/fechas.py y el ajuste "permitir varios ciclos por
mes"). Cuando eso pasa, cualquier consulta que resuelva con `.first()` devuelve
un ciclo arbitrario, y basta con que sea el equivocado para que una venta se
cargue al ciclo que no era o una pantalla muestre cifras de otro. Este modulo
centraliza la regla para que todas las pantallas elijan igual.
"""

from models.asignacion import Asignacion, EstadoAsignacion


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
