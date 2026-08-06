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
