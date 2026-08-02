import enum

from sqlalchemy import Integer, String, ForeignKey, Enum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base


class TipoCliente(enum.Enum):
    NATURAL = "natural"
    EMPRESA = "empresa"


class TipoDocumento(enum.Enum):
    CC = "CC"
    CE = "CE"
    TI = "TI"
    PA = "PA"
    NIT = "NIT"


class Cliente(Base):
    __tablename__ = "clientes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tipo: Mapped[TipoCliente] = mapped_column(Enum(TipoCliente), nullable=False)

    # Nombre completo (natural) o nombre de la empresa
    nombre: Mapped[str] = mapped_column(String(150), nullable=False)
    tipo_documento: Mapped[TipoDocumento] = mapped_column(Enum(TipoDocumento), nullable=False)
    identificacion: Mapped[str] = mapped_column(String(30), nullable=False, unique=True)

    telefono: Mapped[str] = mapped_column(String(30), nullable=False)
    telefono_alterno: Mapped[str | None] = mapped_column(String(30), nullable=True)

    # Solo para empresa
    representante: Mapped[str | None] = mapped_column(String(150), nullable=True)
    correo: Mapped[str | None] = mapped_column(String(150), nullable=True)

    # Ubicacion
    departamento: Mapped[str] = mapped_column(String(100), nullable=False)
    municipio: Mapped[str] = mapped_column(String(100), nullable=False)
    centro_poblado: Mapped[str | None] = mapped_column(String(150), nullable=True)
    corregimiento: Mapped[str | None] = mapped_column(String(150), nullable=True)
    barrio: Mapped[str | None] = mapped_column(String(150), nullable=True)
    direccion: Mapped[str] = mapped_column(String(200), nullable=False)
    referencia: Mapped[str | None] = mapped_column(String(200), nullable=True)
    zona_id: Mapped[int] = mapped_column(ForeignKey("zonas.id"), nullable=False)

    zona: Mapped["Zona"] = relationship(back_populates="clientes")
    deudas: Mapped[list["Deuda"]] = relationship(back_populates="cliente")
