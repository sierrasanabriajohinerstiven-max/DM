from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base


class Ubicacion(Base):
    __tablename__ = "ubicaciones"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    departamento: Mapped[str] = mapped_column(String(100), nullable=False)
    municipio: Mapped[str] = mapped_column(String(100), nullable=False)
    centro_poblado: Mapped[str | None] = mapped_column(String(150), nullable=True)
    corregimiento: Mapped[str | None] = mapped_column(String(150), nullable=True)
    barrio: Mapped[str | None] = mapped_column(String(150), nullable=True)
