from sqlalchemy import Integer, String, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base


class Ubicacion(Base):
    """Un lugar del catalogo: hasta donde llega el detalle que se conozca.

    Pertenece a una zona porque asi reparte la empresa el territorio, y es por
    zona como se le asigna a un vendedor. Admite nulos: las ubicaciones que se
    cargaron antes de que las zonas existieran no tienen a cual pertenecer, y
    inventarselo seria peor que dejarlas sin repartir.
    """

    __tablename__ = "ubicaciones"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    zona_id: Mapped[int | None] = mapped_column(ForeignKey("zonas.id"), nullable=True)
    departamento: Mapped[str] = mapped_column(String(100), nullable=False)
    municipio: Mapped[str] = mapped_column(String(100), nullable=False)
    centro_poblado: Mapped[str | None] = mapped_column(String(150), nullable=True)
    corregimiento: Mapped[str | None] = mapped_column(String(150), nullable=True)
    barrio: Mapped[str | None] = mapped_column(String(150), nullable=True)

    zona: Mapped["Zona"] = relationship(back_populates="ubicaciones")

    @property
    def descripcion(self) -> str:
        """De lo mas fino a lo mas grueso, que es como se nombra un lugar al hablar."""
        partes = [self.barrio, self.corregimiento, self.centro_poblado, self.municipio]
        return ", ".join(p for p in partes if p)
