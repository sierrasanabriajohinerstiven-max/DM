from datetime import datetime

from sqlalchemy import Integer, Float, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base


class AsignacionMovimiento(Base):
    """Log de cada adicion de mercancia a una asignacion mensual (fecha + cuanto se agrego),
    para poder reconstruir cuanto tenia un vendedor acumulado hasta un dia especifico."""

    __tablename__ = "asignacion_movimientos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    asignacion_id: Mapped[int] = mapped_column(ForeignKey("asignaciones.id"), nullable=False)
    producto_id: Mapped[int] = mapped_column(ForeignKey("productos.id"), nullable=False)
    # La entrega de la que forma parte, o sea el recibo en que salio impreso.
    # Admite nulos por las bases anteriores a que la entrega fuera un documento.
    entrega_id: Mapped[int | None] = mapped_column(
        ForeignKey("entregas_mercancia.id"), nullable=True
    )
    fecha: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    cantidad: Mapped[int] = mapped_column(Integer, nullable=False)
    # Precio exacto de esta entrega concreta. Queda como rastro: el calculo de la
    # deuda usa el promedio guardado en AsignacionDetalle.
    precio_unitario: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    asignacion: Mapped["Asignacion"] = relationship()
    producto: Mapped["Producto"] = relationship()
    entrega: Mapped["EntregaMercancia"] = relationship(back_populates="movimientos")
