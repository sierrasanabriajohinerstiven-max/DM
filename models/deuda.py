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
    # Ambos quedan vacios cuando la venta a credito la hizo la empresa directamente:
    # no hay vendedor que responda por ese fiado ni mercancia asignada de donde salio.
    empleado_id: Mapped[int | None] = mapped_column(ForeignKey("empleados.id"), nullable=True)
    producto_id: Mapped[int] = mapped_column(ForeignKey("productos.id"), nullable=False)
    asignacion_detalle_id: Mapped[int | None] = mapped_column(
        ForeignKey("asignacion_detalle.id"), nullable=True
    )
    venta_id: Mapped[int | None] = mapped_column(ForeignKey("ventas.id"), nullable=True)

    cantidad: Mapped[int] = mapped_column(Integer, nullable=False)
    # cantidad * precio_unitario es el monto pendiente de esa linea (no un precio
    # de producto real): al crear la venta a credito se reparte el saldo sin pagar
    # proporcionalmente entre los productos vendidos.
    precio_unitario: Mapped[float] = mapped_column(Float, nullable=False)
    # Cuanto ha abonado el cliente de esta linea. Cuando llega al monto total
    # (cantidad * precio_unitario) la linea pasa sola a PAGADA.
    monto_pagado: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    fecha: Mapped[date] = mapped_column(Date, nullable=False)
    estado: Mapped[EstadoDeuda] = mapped_column(Enum(EstadoDeuda), nullable=False, default=EstadoDeuda.PENDIENTE)
    fecha_pago: Mapped[date] = mapped_column(Date, nullable=True)

    cliente: Mapped["Cliente"] = relationship(back_populates="deudas")
    empleado: Mapped["Empleado"] = relationship(back_populates="deudas")
    producto: Mapped["Producto"] = relationship()
    asignacion_detalle: Mapped["AsignacionDetalle"] = relationship(back_populates="deudas")
    venta: Mapped["Venta"] = relationship()

    @property
    def monto_pendiente(self) -> float:
        """Lo que falta por cobrar de esta linea.

        Vive aqui y no repartido en cada controlador porque olvidar el descuento
        es silencioso: la deuda sigue apareciendo completa despues de que el
        cliente ya abono, y en el cierre eso hace ver como respaldada una plata
        que en realidad el vendedor ya tiene en el bolsillo."""
        return round(self.cantidad * self.precio_unitario - self.monto_pagado, 2)
