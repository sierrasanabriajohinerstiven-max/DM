from datetime import datetime

from sqlalchemy import Integer, Float, String, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base


class EntregaDinero(Base):
    """Dinero que el vendedor le entrega a la empresa durante el mes (abonos parciales),
    descuenta del saldo de mercancia asignada de ese mes."""

    __tablename__ = "entregas_dinero"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    asignacion_id: Mapped[int] = mapped_column(ForeignKey("asignaciones.id"), nullable=False)
    # Factura de entrega que se esta pagando: el vendedor abona contra el papel
    # que firmo, no contra el saldo del mes entero. Admite nulos por los abonos
    # anteriores a este cambio, que se hicieron contra el ciclo completo.
    entrega_id: Mapped[int | None] = mapped_column(
        ForeignKey("entregas_mercancia.id"), nullable=True
    )
    # Numero del recibo de abono. Se asigna al emitirlo y queda fijo.
    consecutivo: Mapped[int | None] = mapped_column(Integer, nullable=True, unique=True)

    fecha: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    monto: Mapped[float] = mapped_column(Float, nullable=False)
    observaciones: Mapped[str | None] = mapped_column(String(300), nullable=True)

    asignacion: Mapped["Asignacion"] = relationship(back_populates="entregas")
    entrega: Mapped["EntregaMercancia"] = relationship()
