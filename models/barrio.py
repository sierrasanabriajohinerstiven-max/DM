from sqlalchemy import Integer, String, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base


class Barrio(Base):
    __tablename__ = "barrios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(100), nullable=False)
    zona_id: Mapped[int] = mapped_column(ForeignKey("zonas.id"), nullable=False)

    zona: Mapped["Zona"] = relationship(back_populates="barrios")
    clientes: Mapped[list["Cliente"]] = relationship(back_populates="barrio")
