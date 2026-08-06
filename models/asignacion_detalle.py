from sqlalchemy import Integer, ForeignKey, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base


class AsignacionDetalle(Base):
    """Cantidades de un producto dentro de la asignación mensual de un empleado."""

    __tablename__ = "asignacion_detalle"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    asignacion_id: Mapped[int] = mapped_column(ForeignKey("asignaciones.id"), nullable=False)
    producto_id: Mapped[int] = mapped_column(ForeignKey("productos.id"), nullable=False)

    cantidad_trasladada: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cantidad_nueva: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cantidad_vendida: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cantidad_sobrante: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    sobrante_resuelto: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    asignacion: Mapped["Asignacion"] = relationship(back_populates="detalles")
    producto: Mapped["Producto"] = relationship()
    deudas: Mapped[list["Deuda"]] = relationship(back_populates="asignacion_detalle")
