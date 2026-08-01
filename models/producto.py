import enum

from sqlalchemy import Integer, String, Float, Enum
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base


class UnidadMedida(enum.Enum):
    GRAMOS = "g"
    KILOGRAMOS = "kg"
    LITROS = "l"
    GALONES = "gal"


class Producto(Base):
    __tablename__ = "productos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(100), nullable=False)
    precio: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    stock: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cantidad_medida: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    unidad_medida: Mapped[UnidadMedida] = mapped_column(
        Enum(UnidadMedida), nullable=False, default=UnidadMedida.GRAMOS
    )
