from datetime import datetime

from sqlalchemy import Integer, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base


class EntregaMercancia(Base):
    """Una salida de mercancia concreta hacia un vendedor: lo que se le entrego
    en un momento dado, con su propio numero de recibo.

    La asignacion mensual es la cuenta acumulada del vendedor. Pero la empresa le
    agrega productos casi a diario y le entrega un papel cada vez, asi que el
    documento no puede ser la asignacion entera: cada entrega es la suya, con lo
    de ese dia y a los precios de ese dia.
    """

    __tablename__ = "entregas_mercancia"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    asignacion_id: Mapped[int] = mapped_column(ForeignKey("asignaciones.id"), nullable=False)
    fecha: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    # Numero del recibo. Se asigna la primera vez que se emite y queda fijo: si
    # se generara al imprimir, cada reimpresion daria un numero distinto y el
    # papel del vendedor no coincidiria con el registro.
    consecutivo: Mapped[int | None] = mapped_column(Integer, nullable=True, unique=True)

    asignacion: Mapped["Asignacion"] = relationship()
    movimientos: Mapped[list["AsignacionMovimiento"]] = relationship(back_populates="entrega")
