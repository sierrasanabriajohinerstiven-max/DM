from sqlalchemy import Integer, String, Float, Boolean, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base


class PresentacionProducto(Base):
    """Una forma en que un producto se compra o se vende ademas de su unidad base.

    Ej: el producto se controla en stock por unidad suelta (unidad_base del
    Producto), pero tambien se vende por "Canastilla" (factor 24) o "Paquete"
    (factor 6). Vender 1 canastilla descuenta 24 unidades del stock base.
    """

    __tablename__ = "presentaciones_producto"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    producto_id: Mapped[int] = mapped_column(ForeignKey("productos.id"), nullable=False)

    nombre: Mapped[str] = mapped_column(String(40), nullable=False)
    # Cuantas unidades base equivalen a 1 de esta presentacion (ej. 1 canastilla = 24).
    factor: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    precio: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    # La presentacion que aparece seleccionada por defecto al vender este producto.
    es_predeterminada: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    producto: Mapped["Producto"] = relationship(back_populates="presentaciones")
