import enum
from datetime import datetime

from sqlalchemy import Integer, Float, String, ForeignKey, DateTime, Enum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base


class TipoPago(enum.Enum):
    CONTADO = "contado"
    CREDITO = "credito"


class Venta(Base):
    """La venta de uno o mas productos a un cliente.

    Normalmente la hace un vendedor con la mercancia que tiene asignada, pero la
    empresa tambien puede venderle directo al cliente: en ese caso no hay vendedor
    y el producto sale del inventario general."""

    __tablename__ = "ventas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Numero impreso en la factura. Propio y correlativo: nunca se reutiliza
    # aunque se borre una venta, porque la factura ya fue entregada al cliente.
    consecutivo: Mapped[int] = mapped_column(Integer, nullable=False, unique=True, default=0)
    # Vacio cuando la venta la hizo la empresa directamente.
    empleado_id: Mapped[int | None] = mapped_column(ForeignKey("empleados.id"), nullable=True)
    # De que mercancia salio el producto. Tambien vacio en la venta directa, que
    # sale del inventario general. Se guarda porque deducirlo despues por mes se
    # rompe justo cuando un vendedor recibe dos mercancias en el mismo mes.
    asignacion_id: Mapped[int | None] = mapped_column(
        ForeignKey("asignaciones.id"), nullable=True
    )
    cliente_id: Mapped[int] = mapped_column(ForeignKey("clientes.id"), nullable=False)
    fecha: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    tipo_pago: Mapped[TipoPago] = mapped_column(Enum(TipoPago), nullable=False)
    monto_efectivo: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    monto_electronico: Mapped[float] = mapped_column(Float, nullable=False, default=0)

    empleado: Mapped["Empleado"] = relationship()
    cliente: Mapped["Cliente"] = relationship()
    detalles: Mapped[list["VentaDetalle"]] = relationship(back_populates="venta")


class VentaDetalle(Base):
    __tablename__ = "venta_detalle"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    venta_id: Mapped[int] = mapped_column(ForeignKey("ventas.id"), nullable=False)
    producto_id: Mapped[int] = mapped_column(ForeignKey("productos.id"), nullable=False)
    # Cantidad en la PRESENTACION elegida (ej. "2" canastillas), no en unidad
    # base. Para saber cuanto se descuento del stock real, multiplicar por
    # factor_presentacion.
    cantidad: Mapped[float] = mapped_column(Float, nullable=False)
    precio_unitario: Mapped[float] = mapped_column(Float, nullable=False)

    # Que presentacion se vendio (canastilla, paquete...). Vacio si se vendio
    # en la unidad base del producto (unidad, litro, etc.) directamente.
    presentacion_id: Mapped[int | None] = mapped_column(
        ForeignKey("presentaciones_producto.id"), nullable=True
    )
    # Copia del factor al momento de la venta: si despues se edita o se borra
    # la presentacion, esta factura sigue explicando cuanto stock salio.
    factor_presentacion: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    presentacion_nombre: Mapped[str | None] = mapped_column(String(40), nullable=True)

    venta: Mapped["Venta"] = relationship(back_populates="detalles")
    producto: Mapped["Producto"] = relationship()
    presentacion: Mapped["PresentacionProducto"] = relationship()

    @property
    def cantidad_base(self) -> float:
        """Cuanto se descontó del stock real (siempre en unidad base)."""
        return self.cantidad * self.factor_presentacion
