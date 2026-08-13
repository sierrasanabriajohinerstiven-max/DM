"""Clientes bloqueados por deuda vencida.

Bloqueado no es un campo que se guarde, sino un estado que se calcula: un
cliente esta bloqueado mientras tenga alguna deuda pendiente cuyo plazo ya
paso. Se hizo asi a proposito:

- Se desbloquea solo en cuanto paga, sin que nadie tenga que acordarse de
  quitarle una marca.
- Sigue al ajuste "plazo de los fiados": si se cambia el plazo, los bloqueos se
  recalculan con el, igual que ya pasaba con las fechas de vencimiento.
- No puede quedar desincronizado con las deudas, que es lo que pasaria con una
  columna `bloqueado` que hubiera que mantener a mano.

El vencimiento se mide igual que en el listado de deudores: fecha de la deuda
mas los dias de plazo. Un abono parcial no desbloquea, porque la deuda sigue
pendiente y sigue vencida.
"""

from datetime import date, timedelta

from models.deuda import Deuda, EstadoDeuda

MENSAJE_BLOQUEO = (
    "Este cliente se encuentra bloqueado por mora, por lo tanto no se le "
    "podrán realizar ventas hasta que abone lo que debe."
)


def _vencidas(session, plazo: int, cliente_id: int | None = None) -> list[Deuda]:
    limite = date.today() - timedelta(days=plazo)
    consulta = session.query(Deuda).filter(
        Deuda.estado == EstadoDeuda.PENDIENTE,
        # Vencida = se fio antes de la fecha a partir de la cual todavia hay plazo.
        Deuda.fecha < limite,
    )
    if cliente_id is not None:
        consulta = consulta.filter(Deuda.cliente_id == cliente_id)
    # El monto pendiente no se puede filtrar en SQL (es una propiedad calculada),
    # asi que se descarta aqui lo que ya quedo en cero por redondeo.
    return [d for d in consulta.all() if d.monto_pendiente > 0.01]


def clientes_bloqueados(session, plazo: int) -> set[int]:
    """Ids de los clientes con al menos una deuda vencida sin pagar."""
    return {d.cliente_id for d in _vencidas(session, plazo)}


def deuda_vencida_de(session, plazo: int, cliente_id: int) -> float:
    """Cuanto debe de lo ya vencido. Cero significa que no esta bloqueado."""
    return round(sum(d.monto_pendiente for d in _vencidas(session, plazo, cliente_id)), 2)
