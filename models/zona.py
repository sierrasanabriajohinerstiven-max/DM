from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base


class Zona(Base):
    """Un trozo del territorio, del tamano que la empresa decida.

    No es un lugar: es un grupo de lugares. Una zona puede cubrir un municipio
    entero, tres barrios y un corregimiento, y es la unidad con la que se le
    reparte el territorio a cada vendedor.
    """

    __tablename__ = "zonas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)

    ubicaciones: Mapped[list["Ubicacion"]] = relationship(
        back_populates="zona", order_by="Ubicacion.municipio"
    )
    clientes: Mapped[list["Cliente"]] = relationship(back_populates="zona")
    empleados: Mapped[list["Empleado"]] = relationship(back_populates="zona")
