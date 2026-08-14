from datetime import datetime

from sqlalchemy import Integer, Float, String, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base


class AbonoCliente(Base):
    """Cada pago que un cliente hace sobre una deuda ya contraida.

    Antes esto solo movia Deuda.monto_pagado, que es un acumulado: no quedaba
    la fecha del pago, ni su monto por separado, ni quien recibio la plata. Sin
    ese registro no se puede saber cuanto dinero de la empresa lleva encima un
    vendedor que todavia no ha ido a entregarlo.
    """

    __tablename__ = "abonos_cliente"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    cliente_id: Mapped[int] = mapped_column(ForeignKey("clientes.id"), nullable=False)
    # Quien recibio la plata. Vacio cuando cobro la empresa: pasa con las ventas
    # directas, donde no hubo vendedor de por medio.
    empleado_id: Mapped[int | None] = mapped_column(ForeignKey("empleados.id"), nullable=True)
    venta_id: Mapped[int | None] = mapped_column(ForeignKey("ventas.id"), nullable=True)

    # Numero del recibo de abono. Se asigna al emitirlo y queda fijo.
    consecutivo: Mapped[int | None] = mapped_column(Integer, nullable=True, unique=True)

    fecha: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    monto: Mapped[float] = mapped_column(Float, nullable=False)
    observaciones: Mapped[str | None] = mapped_column(String(300), nullable=True)

    cliente: Mapped["Cliente"] = relationship()
    empleado: Mapped["Empleado"] = relationship()
    venta: Mapped["Venta"] = relationship()
