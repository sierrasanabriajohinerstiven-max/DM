from datetime import datetime

from sqlalchemy import Integer, Float, String, ForeignKey, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base


class Cierre(Base):
    """Cierre de ruta: liquidacion de dinero y mercancia de una asignacion."""

    __tablename__ = "cierres"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    asignacion_id: Mapped[int] = mapped_column(ForeignKey("asignaciones.id"), nullable=False, unique=True)
    fecha_hora: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    efectivo_entregado: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    transferencias: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    observaciones: Mapped[str | None] = mapped_column(String(1000), nullable=True)

    asignacion: Mapped["Asignacion"] = relationship()
