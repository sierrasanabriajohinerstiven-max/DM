"""Libreta de caja: entradas y salidas de plata que el dueño anota a mano.

Es aparte de las ventas y los fiados de la tienda — sirve para llevar el
control personal del dinero sin tener que usar el cuaderno (ganancias que se
retira, gastos, préstamos, lo que sea).
"""

import enum
from datetime import datetime

from sqlalchemy import DateTime, Enum, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base


class TipoApunte(enum.Enum):
    ENTRA = "entra"   # plata que entra (ganancia, un pago que recibió, etc.)
    SALE = "sale"     # plata que sale (un gasto, un pago que hizo, etc.)


class ApunteCaja(Base):
    __tablename__ = "apuntes_caja"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fecha: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)
    tipo: Mapped[TipoApunte] = mapped_column(Enum(TipoApunte), nullable=False)
    monto: Mapped[float] = mapped_column(Float, nullable=False)
    concepto: Mapped[str] = mapped_column(String(200), nullable=False)
    #: etiqueta libre para agrupar ("mercado", "arriendo", "préstamo"…)
    categoria: Mapped[str | None] = mapped_column(String(60), nullable=True)
