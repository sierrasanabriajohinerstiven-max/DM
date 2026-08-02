from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base


class Zona(Base):
    __tablename__ = "zonas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)

    clientes: Mapped[list["Cliente"]] = relationship(back_populates="zona")
    empleados: Mapped[list["Empleado"]] = relationship(back_populates="zona")
