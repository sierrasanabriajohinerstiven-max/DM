import enum
from datetime import date

from sqlalchemy import Integer, Float, ForeignKey, Date, Enum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base


class EstadoDeuda(enum.Enum):
    PENDIENTE = "pendiente"
    PAGADA = "pagada"


class Deuda(Base):
    __tablename__ = "deudas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    cliente_id: Mapped[int] = mapped_column(ForeignKey("clientes.id"), nullable=False)
    empleado_id: Mapped[int] = mapped_column(ForeignKey("empleados.id"), nullable=False)
    producto_id: Mapped[int] = mapped_column(ForeignKey("productos.id"), nullable=False)
    asignacion_detalle_id: Mapped[int] = mapped_column(ForeignKey("asignacion_detalle.id"), nullable=False)
    venta_id: Mapped[int | None] = mapped_column(ForeignKey("ventas.id"), nullable=True)

    cantidad: Mapped[int] = mapped_column(Integer, nullable=False)
    precio_unitario: Mapped[float] = mapped_column(Float, nullable=False)
    fecha: Mapped[date] = mapped_column(Date, nullable=False)
    estado: Mapped[EstadoDeuda] = mapped_column(Enum(EstadoDeuda), nullable=False, default=EstadoDeuda.PENDIENTE)
    fecha_pago: Mapped[date] = mapped_column(Date, nullable=True)

    cliente: Mapped["Cliente"] = relationship(back_populates="deudas")
    empleado: Mapped["Empleado"] = relationship(back_populates="deudas")
    producto: Mapped["Producto"] = relationship()
    asignacion_detalle: Mapped["AsignacionDetalle"] = relationship(back_populates="deudas")
    venta: Mapped["Venta"] = relationship()
