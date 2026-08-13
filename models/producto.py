import enum

from sqlalchemy import Integer, String, Float, Enum
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base


class UnidadMedida(enum.Enum):
    GRAMOS = "g"
    KILOGRAMOS = "kg"
    LITROS = "l"
    GALONES = "gal"


class Recipiente(enum.Enum):
    """Envases en que se despacha el producto. Es la medida principal de venta."""

    PIMPINA = "pimpina"
    TARRO = "tarro"
    BOLSA = "bolsa"
    GALON = "galon"
    UNIDAD = "unidad"


ETIQUETAS_RECIPIENTE = {
    Recipiente.PIMPINA: "Pimpina",
    Recipiente.TARRO: "Tarro",
    Recipiente.BOLSA: "Bolsa",
    Recipiente.GALON: "Galón",
    Recipiente.UNIDAD: "Unidad",
}

ETIQUETAS_UNIDAD = {
    UnidadMedida.GRAMOS: "g",
    UnidadMedida.KILOGRAMOS: "kg",
    UnidadMedida.LITROS: "L",
    UnidadMedida.GALONES: "gal",
}

# Con cantidad 1 se lee mejor el nombre completo: "Pimpina (Galón)" y no "Pimpina (1 gal)".
ETIQUETAS_UNIDAD_SINGULAR = {
    UnidadMedida.LITROS: "Litro",
    UnidadMedida.GALONES: "Galón",
}


class Producto(Base):
    __tablename__ = "productos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    codigo: Mapped[str] = mapped_column(String(30), nullable=False, unique=True, default="")
    nombre: Mapped[str] = mapped_column(String(100), nullable=False)
    precio: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    stock: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # Umbral propio: un producto que rota cien unidades al mes no puede avisar
    # con el mismo margen que uno que rota cinco.
    stock_minimo: Mapped[int] = mapped_column(Integer, nullable=False, default=15)

    recipiente: Mapped[Recipiente] = mapped_column(
        Enum(Recipiente), nullable=False, default=Recipiente.UNIDAD
    )

    # Peso/volumen opcional: cantidad 0 significa que no se cargó.
    cantidad_medida: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    unidad_medida: Mapped[UnidadMedida] = mapped_column(
        Enum(UnidadMedida), nullable=False, default=UnidadMedida.GRAMOS
    )

    @property
    def medida_texto(self) -> str:
        """'500 g', 'Galón', o vacío si no se cargó peso."""
        if not self.cantidad_medida:
            return ""
        if self.cantidad_medida == 1 and self.unidad_medida in ETIQUETAS_UNIDAD_SINGULAR:
            return ETIQUETAS_UNIDAD_SINGULAR[self.unidad_medida]
        return f"{self.cantidad_medida:g} {ETIQUETAS_UNIDAD[self.unidad_medida]}"

    @property
    def descripcion(self) -> str:
        """Columna 'Descripción' de la factura: recipiente y, si se cargó, el peso."""
        recipiente = ETIQUETAS_RECIPIENTE[self.recipiente]
        medida = self.medida_texto
        return f"{recipiente} ({medida})" if medida else recipiente
