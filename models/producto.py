import enum

from sqlalchemy import Integer, String, Float, Enum, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base


class UnidadBase(enum.Enum):
    """La unidad en la que se controla el stock REAL del producto.

    Las presentaciones de venta (ver PresentacionProducto) siempre convierten
    a esta unidad: por eso una canastilla tiene sentido para un producto en
    UNIDAD (24 unidades) y un galon tiene sentido para uno en LITROS (3.78 L).
    """

    UNIDAD = "unidad"
    GRAMOS = "g"
    KILOGRAMOS = "kg"
    MILILITROS = "ml"
    LITROS = "l"
    GALONES = "gal"


ETIQUETAS_UNIDAD_BASE = {
    UnidadBase.UNIDAD: "unidad",
    UnidadBase.GRAMOS: "g",
    UnidadBase.KILOGRAMOS: "kg",
    UnidadBase.MILILITROS: "ml",
    UnidadBase.LITROS: "L",
    UnidadBase.GALONES: "gal",
}


class Producto(Base):
    __tablename__ = "productos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Codigo interno (SKU) que el negocio le pone al producto. No es el codigo de
    # barras: uno se digita a mano y es siempre unico, el otro se escanea y puede
    # no existir (productos sin empacar, como el pan hecho en el momento).
    codigo: Mapped[str] = mapped_column(String(30), nullable=False, unique=True, default="")
    codigo_barras: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=True)

    nombre: Mapped[str] = mapped_column(String(150), nullable=False)
    categoria_id: Mapped[int | None] = mapped_column(ForeignKey("categorias.id"), nullable=True)

    # Precio de venta por unidad base. Si el producto se vende principalmente
    # por presentaciones (canastilla, paquete...), este precio es el de la
    # unidad suelta y cada PresentacionProducto trae el suyo propio.
    precio: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    # Stock SIEMPRE en unidad base (nunca en canastillas ni paquetes), para que
    # nunca haya dos numeros que se puedan desincronizar entre si.
    stock: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    # Umbral propio: un producto que rota cien unidades al mes no puede avisar
    # con el mismo margen que uno que rota cinco.
    stock_minimo: Mapped[float] = mapped_column(Float, nullable=False, default=15.0)

    unidad_base: Mapped[UnidadBase] = mapped_column(
        Enum(UnidadBase), nullable=False, default=UnidadBase.UNIDAD
    )

    categoria: Mapped["Categoria"] = relationship()
    presentaciones: Mapped[list["PresentacionProducto"]] = relationship(
        back_populates="producto",
        cascade="all, delete-orphan",
        order_by="PresentacionProducto.id",
    )

    @property
    def descripcion(self) -> str:
        """Columna 'Descripción' de la factura y del libro de movimientos."""
        return self.nombre

    @property
    def unidad_texto(self) -> str:
        return ETIQUETAS_UNIDAD_BASE[self.unidad_base]

    def stock_en_presentacion(self, presentacion: "PresentacionProducto") -> float:
        """Cuantas unidades de esa presentacion caben en el stock actual (para
        mostrar, ej: '3 canastillas y 5 sueltas' en vez de solo '77 unidades')."""
        if presentacion.factor <= 0:
            return 0.0
        return self.stock / presentacion.factor
