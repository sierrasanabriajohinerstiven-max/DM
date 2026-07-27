import enum
from datetime import date

from sqlalchemy import Integer, ForeignKey, Date, Enum, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base


class EstadoAsignacion(enum.Enum):
    ABIERTA = "abierta"
    CERRADA = "cerrada"


class Asignacion(Base):
    """Asignación mensual de mercancía a un distribuidor (empleado)."""

    __tablename__ = "asignaciones"
    __table_args__ = (UniqueConstraint("empleado_id", "periodo", name="uq_empleado_periodo"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    empleado_id: Mapped[int] = mapped_column(ForeignKey("empleados.id"), nullable=False)
    periodo: Mapped[date] = mapped_column(Date, nullable=False)  # primer día del mes
    estado: Mapped[EstadoAsignacion] = mapped_column(
        Enum(EstadoAsignacion), nullable=False, default=EstadoAsignacion.ABIERTA
    )

    empleado: Mapped["Empleado"] = relationship(back_populates="asignaciones")
    detalles: Mapped[list["AsignacionDetalle"]] = relationship(back_populates="asignacion")
