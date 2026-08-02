from sqlalchemy import Integer, String, Boolean, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base


class Empleado(Base):
    __tablename__ = "empleados"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(150), nullable=False)
    identificacion: Mapped[str] = mapped_column(String(30), nullable=False, unique=True)
    telefono: Mapped[str] = mapped_column(String(30), nullable=True)
    correo: Mapped[str] = mapped_column(String(150), nullable=False)
    tipo_sangre: Mapped[str | None] = mapped_column(String(5), nullable=True)
    activo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    # Ubicacion
    departamento: Mapped[str] = mapped_column(String(100), nullable=False)
    municipio: Mapped[str] = mapped_column(String(100), nullable=False)
    centro_poblado: Mapped[str | None] = mapped_column(String(150), nullable=True)
    corregimiento: Mapped[str | None] = mapped_column(String(150), nullable=True)
    barrio: Mapped[str | None] = mapped_column(String(150), nullable=True)
    direccion: Mapped[str] = mapped_column(String(200), nullable=False)
    referencia: Mapped[str | None] = mapped_column(String(200), nullable=True)
    zona_id: Mapped[int] = mapped_column(ForeignKey("zonas.id"), nullable=False)

    zona: Mapped["Zona"] = relationship(back_populates="empleados")
    asignaciones: Mapped[list["Asignacion"]] = relationship(back_populates="empleado")
    deudas: Mapped[list["Deuda"]] = relationship(back_populates="empleado")
