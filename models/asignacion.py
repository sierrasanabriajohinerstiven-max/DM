import enum
from datetime import date, datetime

from sqlalchemy import Integer, ForeignKey, Date, DateTime, Enum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base


class EstadoAsignacion(enum.Enum):
    ABIERTA = "abierta"
    CERRADA = "cerrada"


class Asignacion(Base):
    """Asignación mensual de mercancía a un distribuidor (empleado)."""

    __tablename__ = "asignaciones"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Numero del recibo de entrega. Se asigna la primera vez que se emite y queda
    # fijo: si se generara al imprimir, cada reimpresion daria un numero distinto
    # y el papel del vendedor no coincidiria con el registro.
    consecutivo: Mapped[int | None] = mapped_column(Integer, nullable=True, unique=True)
    empleado_id: Mapped[int] = mapped_column(ForeignKey("empleados.id"), nullable=False)
    periodo: Mapped[date] = mapped_column(Date, nullable=False)  # primer día del mes
    fecha_creacion: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    fecha_limite: Mapped[date | None] = mapped_column(Date, nullable=True)
    estado: Mapped[EstadoAsignacion] = mapped_column(
        Enum(EstadoAsignacion), nullable=False, default=EstadoAsignacion.ABIERTA
    )

    empleado: Mapped["Empleado"] = relationship(back_populates="asignaciones")
    detalles: Mapped[list["AsignacionDetalle"]] = relationship(back_populates="asignacion")
    entregas: Mapped[list["EntregaDinero"]] = relationship(back_populates="asignacion")
