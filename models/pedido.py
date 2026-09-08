"""Libreta de pedidos: recordatorios de lo que hay que comprar (para surtir el
negocio) y de lo que pidió una tienda mayorista.

No toca el inventario ni las ventas — es un cuaderno para no olvidarse. Cuando
un pedido queda hecho se marca "listo" y sale de la lista de pendientes.
"""

import enum
from datetime import date, datetime

from sqlalchemy import Date, DateTime, Enum, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base


class TipoPedido(enum.Enum):
    NEGOCIO = "negocio"   # lo que hay que comprarle a un proveedor para surtir
    TIENDA = "tienda"     # lo que una tienda mayorista pidió


class EstadoPedido(enum.Enum):
    PENDIENTE = "pendiente"
    LISTO = "listo"       # ya se compró / ya se preparó y entregó


class Pedido(Base):
    __tablename__ = "pedidos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    creado: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)
    tipo: Mapped[TipoPedido] = mapped_column(Enum(TipoPedido), nullable=False)
    #: a quién: el proveedor, o el nombre de la tienda que lo pidió
    para_quien: Mapped[str] = mapped_column(String(150), nullable=False)
    #: la lista, escrita a mano ("2 canastillas de gaseosa, 1 bulto de arroz…")
    detalle: Mapped[str] = mapped_column(Text, nullable=False)
    estado: Mapped[EstadoPedido] = mapped_column(
        Enum(EstadoPedido), nullable=False, default=EstadoPedido.PENDIENTE)
    #: para cuándo se necesita (opcional)
    fecha_limite: Mapped[date | None] = mapped_column(Date, nullable=True)
    notas: Mapped[str | None] = mapped_column(String(300), nullable=True)
    completado: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
