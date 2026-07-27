from sqlalchemy import Integer, String, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base


class Empleado(Base):
    __tablename__ = "empleados"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(150), nullable=False)
    identificacion: Mapped[str] = mapped_column(String(30), nullable=False, unique=True)
    telefono: Mapped[str] = mapped_column(String(30), nullable=True)
    activo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    asignaciones: Mapped[list["Asignacion"]] = relationship(back_populates="empleado")
    deudas: Mapped[list["Deuda"]] = relationship(back_populates="empleado")
