from sqlalchemy import Integer, String, Float
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base


class Producto(Base):
    __tablename__ = "productos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(100), nullable=False)
    precio: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    stock: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    stock_minimo: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    peso_neto_gramos: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
