import enum
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base


class TipoDevolucion(enum.Enum):
    PARCIAL = "parcial"     # queda algo de la venta sin devolver
    TOTAL = "total"         # con esta devolucion la venta queda completamente devuelta (anulada)


class Devolucion(Base):
    """Una devolucion (o anulacion) de lo vendido en una factura.

    Es un documento NUEVO, con su propio numero de la serie unica de recibos: la
    factura original no se modifica ni se borra, y su consecutivo no se reutiliza.
    Lo devuelto de cada linea esta en `DevolucionDetalle`; lo que una factura lleva
    devuelto es la suma de sus devoluciones.
    """

    __tablename__ = "devoluciones"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Numero del documento: el mismo del Recibo de tipo DEVOLUCION.
    consecutivo: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)
    venta_id: Mapped[int] = mapped_column(ForeignKey("ventas.id"), nullable=False, index=True)
    fecha: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    tipo: Mapped[TipoDevolucion] = mapped_column(Enum(TipoDevolucion), nullable=False)
    motivo: Mapped[str] = mapped_column(String(300), nullable=False)

    # Valor de lo devuelto, a precio de la factura.
    valor: Mapped[float] = mapped_column(Float, nullable=False)
    # Cuanto de ese valor bajo lo que el cliente aun debia de esa factura...
    aplicado_a_deuda: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    # ...y lo que sobra: dinero que hay que devolverle al cliente. DM lo registra,
    # no mueve la caja (la libreta de caja es manual).
    reembolso: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    # False cuando la mercancia llego danada y no vuelve a existencias.
    reingresa_stock: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    venta: Mapped["Venta"] = relationship()
    detalles: Mapped[list["DevolucionDetalle"]] = relationship(
        back_populates="devolucion", cascade="all, delete-orphan"
    )


class DevolucionDetalle(Base):
    __tablename__ = "devolucion_detalle"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    devolucion_id: Mapped[int] = mapped_column(ForeignKey("devoluciones.id"), nullable=False, index=True)
    venta_detalle_id: Mapped[int] = mapped_column(ForeignKey("venta_detalle.id"), nullable=False, index=True)
    producto_id: Mapped[int] = mapped_column(ForeignKey("productos.id"), nullable=False)

    # En la misma unidad que la linea de la venta (ej. 1 "canastilla")...
    cantidad: Mapped[float] = mapped_column(Float, nullable=False)
    # ...y lo que eso es en unidad base (24), que es lo que vuelve al stock.
    cantidad_base: Mapped[float] = mapped_column(Float, nullable=False)
    precio_unitario: Mapped[float] = mapped_column(Float, nullable=False)

    devolucion: Mapped["Devolucion"] = relationship(back_populates="detalles")
    venta_detalle: Mapped["VentaDetalle"] = relationship()
    producto: Mapped["Producto"] = relationship()
