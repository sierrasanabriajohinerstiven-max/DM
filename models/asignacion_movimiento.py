from datetime import datetime

from sqlalchemy import Integer, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base


class AsignacionMovimiento(Base):
    """Log de cada adicion de mercancia a una asignacion mensual (fecha + cuanto se agrego),
    para poder reconstruir cuanto tenia un vendedor acumulado hasta un dia especifico."""

    __tablename__ = "asignacion_movimientos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    asignacion_id: Mapped[int] = mapped_column(ForeignKey("asignaciones.id"), nullable=False)
    producto_id: Mapped[int] = mapped_column(ForeignKey("productos.id"), nullable=False)
    fecha: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    cantidad: Mapped[int] = mapped_column(Integer, nullable=False)

    asignacion: Mapped["Asignacion"] = relationship()
    producto: Mapped["Producto"] = relationship()
