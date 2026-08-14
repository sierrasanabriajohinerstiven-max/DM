import enum
from datetime import datetime

from sqlalchemy import Integer, String, DateTime, Enum, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base


class TipoRecibo(enum.Enum):
    VENTA = "venta"
    ENTREGA_VENDEDOR = "entrega_vendedor"
    ABONO_CLIENTE = "abono_cliente"
    ABONO_VENDEDOR = "abono_vendedor"


class Recibo(Base):
    """Libro unico de recibos emitidos: ventas a clientes y entregas de mercancia
    a vendedores comparten una sola serie de numeracion.

    El numero es la clave primaria a proposito: asi es la base la que impide que
    dos recibos salgan con el mismo numero, sin depender de que el contador se
    consulte siempre bien.
    """

    __tablename__ = "recibos"

    numero: Mapped[int] = mapped_column(Integer, primary_key=True)
    tipo: Mapped[TipoRecibo] = mapped_column(Enum(TipoRecibo), nullable=False)
    fecha: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    # Texto que distingue de un vistazo un recibo de vendedor de una venta normal.
    descripcion: Mapped[str] = mapped_column(String(300), nullable=False, default="")

    venta_id: Mapped[int | None] = mapped_column(ForeignKey("ventas.id"), nullable=True)
    # Recibos de entrega anteriores a que cada salida tuviera su propio documento:
    # esos numeran la asignacion entera. Los nuevos apuntan a la entrega.
    asignacion_id: Mapped[int | None] = mapped_column(ForeignKey("asignaciones.id"), nullable=True)
    entrega_id: Mapped[int | None] = mapped_column(
        ForeignKey("entregas_mercancia.id"), nullable=True
    )
    # Recibos de abono: el del cliente que paga su fiado y el del vendedor
    # que entrega plata de su mercancia.
    abono_cliente_id: Mapped[int | None] = mapped_column(
        ForeignKey("abonos_cliente.id"), nullable=True
    )
    entrega_dinero_id: Mapped[int | None] = mapped_column(
        ForeignKey("entregas_dinero.id"), nullable=True
    )

    venta: Mapped["Venta"] = relationship()
    asignacion: Mapped["Asignacion"] = relationship()
    entrega: Mapped["EntregaMercancia"] = relationship()
    abono_cliente: Mapped["AbonoCliente"] = relationship()
    entrega_dinero: Mapped["EntregaDinero"] = relationship()
