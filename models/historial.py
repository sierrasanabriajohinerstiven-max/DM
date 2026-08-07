import enum
from datetime import datetime

from sqlalchemy import Integer, String, DateTime, Enum
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base


class TipoAccionHistorial(enum.Enum):
    ASIGNACION = "asignacion"
    CIERRE = "cierre"
    VENTA = "venta"
    DEVOLUCION_INVENTARIO = "devolucion_inventario"
    TRASLADO_ASIGNACION = "traslado_asignacion"
    ENTREGA_DINERO = "entrega_dinero"
    ABONO_CLIENTE = "abono_cliente"
    PRODUCCION = "produccion"
    AJUSTE_INVENTARIO = "ajuste_inventario"


class HistorialAccion(Base):
    """Bitacora de movimientos: quien hizo que y cuando (asignaciones, cierres, ventas, devoluciones)."""

    __tablename__ = "historial_acciones"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fecha: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    tipo: Mapped[TipoAccionHistorial] = mapped_column(Enum(TipoAccionHistorial), nullable=False)
    descripcion: Mapped[str] = mapped_column(String(300), nullable=False)
    involucrados: Mapped[str] = mapped_column(String(300), nullable=False)
