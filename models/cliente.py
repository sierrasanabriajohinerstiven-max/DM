import enum

from sqlalchemy import Integer, String, ForeignKey, Enum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base


class TipoCliente(enum.Enum):
    NATURAL = "natural"
    EMPRESA = "empresa"


class Cliente(Base):
    __tablename__ = "clientes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tipo: Mapped[TipoCliente] = mapped_column(Enum(TipoCliente), nullable=False)
    nombre: Mapped[str] = mapped_column(String(150), nullable=False)
    identificacion: Mapped[str] = mapped_column(String(30), nullable=False, unique=True)
    telefono: Mapped[str] = mapped_column(String(30), nullable=True)
    direccion: Mapped[str] = mapped_column(String(200), nullable=True)
    barrio_id: Mapped[int] = mapped_column(ForeignKey("barrios.id"), nullable=False)

    barrio: Mapped["Barrio"] = relationship(back_populates="clientes")
    deudas: Mapped[list["Deuda"]] = relationship(back_populates="cliente")
