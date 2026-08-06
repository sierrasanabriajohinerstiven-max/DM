from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base


class Consecutivo(Base):
    """Contadores de numeracion de documentos.

    Va aparte de la tabla de ventas a proposito: si el numero se calculara como
    max(consecutivo)+1, al borrar una venta el siguiente documento reutilizaria
    un numero ya entregado a un cliente. Este contador solo sube.
    """

    __tablename__ = "consecutivos"

    nombre: Mapped[str] = mapped_column(String(50), primary_key=True)
    valor: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


NOMBRE_FACTURA = "factura"


def siguiente_numero(session) -> int:
    """Proximo numero de la serie unica de recibos.

    Las ventas a clientes y las entregas de mercancia a vendedores comparten
    numeracion, asi que ambas piden el numero por aqui.
    """
    from sqlalchemy import func

    from models.venta import Venta

    contador = session.get(Consecutivo, NOMBRE_FACTURA)
    if contador is None:
        # Base que ya traia ventas numeradas: el contador arranca en la mas alta.
        maximo = session.query(func.max(Venta.consecutivo)).scalar() or 0
        contador = Consecutivo(nombre=NOMBRE_FACTURA, valor=maximo)
        session.add(contador)
        session.flush()

    contador.valor += 1
    return contador.valor
