from sqlalchemy import Integer, String, Float, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base

# Antes era un enum cerrado (UNIDAD/GRAMOS/KILOGRAMOS/...). Un supermercado
# vende de mas formas de las que cualquier lista fija puede prever (docenas,
# libras, cajas, rollos, metros...), asi que la unidad base es texto libre: la
# pantalla ofrece sugerencias comunes pero el campo acepta cualquier cosa que
# se escriba. No hace falta tabla de conversion entre unidades: cada producto
# solo necesita SU propia unidad, consistente entre su stock y sus
# presentaciones (ver PresentacionProducto).
UNIDAD_BASE_POR_DEFECTO = "unidad"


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

    unidad_base: Mapped[str] = mapped_column(
        String(40), nullable=False, default=UNIDAD_BASE_POR_DEFECTO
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
        return self.unidad_base

    def stock_en_presentacion(self, presentacion: "PresentacionProducto") -> float:
        """Cuantas unidades de esa presentacion caben en el stock actual (para
        mostrar, ej: '3 canastillas y 5 sueltas' en vez de solo '77 unidades')."""
        if presentacion.factor <= 0:
            return 0.0
        return self.stock / presentacion.factor
