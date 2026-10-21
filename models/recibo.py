import enum
from datetime import datetime

from sqlalchemy import Integer, String, DateTime, Enum, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base


class TipoRecibo(enum.Enum):
    VENTA = "venta"
    ABONO_CLIENTE = "abono_cliente"
    # Devolucion o anulacion de una venta: va en la misma serie de numeracion.
    DEVOLUCION = "devolucion"


class Recibo(Base):
    """Libro unico de recibos emitidos: ventas y abonos de clientes comparten
    una sola serie de numeracion.

    El numero es la clave primaria a proposito: asi es la base la que impide que
    dos recibos salgan con el mismo numero, sin depender de que el contador se
    consulte siempre bien.
    """

    __tablename__ = "recibos"

    numero: Mapped[int] = mapped_column(Integer, primary_key=True)
    tipo: Mapped[TipoRecibo] = mapped_column(Enum(TipoRecibo), nullable=False)
    fecha: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    # Texto que distingue de un vistazo un recibo de abono de una venta normal.
    descripcion: Mapped[str] = mapped_column(String(300), nullable=False, default="")

    venta_id: Mapped[int | None] = mapped_column(ForeignKey("ventas.id"), nullable=True)
    # Recibo del abono que el cliente hace sobre su fiado.
    abono_cliente_id: Mapped[int | None] = mapped_column(
        ForeignKey("abonos_cliente.id"), nullable=True
    )

    # Devolucion o anulacion de una venta.
    devolucion_id: Mapped[int | None] = mapped_column(
        ForeignKey("devoluciones.id"), nullable=True
    )

    venta: Mapped["Venta"] = relationship()
    abono_cliente: Mapped["AbonoCliente"] = relationship()
    devolucion: Mapped["Devolucion"] = relationship()
