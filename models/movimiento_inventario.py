import enum
from datetime import datetime

from sqlalchemy import Integer, String, DateTime, Enum, ForeignKey, Float
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base


class TipoMovimiento(enum.Enum):
    PRODUCCION = "produccion"
    # Venta directa de la empresa al cliente: el producto sale del inventario
    # general.
    SALIDA_VENTA = "salida_venta"
    AJUSTE = "ajuste"
    # Mercancia que un cliente devuelve (total o parcialmente) y vuelve a existencias.
    DEVOLUCION = "devolucion"


class MovimientoInventario(Base):
    """Libro de todo lo que mueve el stock de un producto.

    La cantidad va con signo (positiva si entra, negativa si sale), de modo que
    la suma de los movimientos de un producto tiene que dar exactamente su stock
    actual. Ese es el invariante que permite auditar una diferencia: si no cuadra,
    algo cambio el stock por fuera de este libro.
    """

    __tablename__ = "movimientos_inventario"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    producto_id: Mapped[int] = mapped_column(ForeignKey("productos.id"), nullable=False)
    tipo: Mapped[TipoMovimiento] = mapped_column(Enum(TipoMovimiento), nullable=False)

    # Float y no Integer: un producto en unidad_base LITROS o KILOGRAMOS se
    # mueve en fracciones (ej. venden 0.5 L), no solo en enteros.
    cantidad: Mapped[float] = mapped_column(Float, nullable=False)
    # Stock que quedo despues de aplicar este movimiento. Se guarda para poder
    # leer el libro como un extracto, sin recalcular desde el principio.
    stock_resultante: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    fecha: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    motivo: Mapped[str | None] = mapped_column(String(300), nullable=True)

    producto: Mapped["Producto"] = relationship()
