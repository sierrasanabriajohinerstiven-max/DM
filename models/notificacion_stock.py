from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base


class NotificacionStock(Base):
    """Estado de la alerta de stock bajo de un producto: leida y/o silenciada.

    Las notificaciones no son mensajes guardados, se calculan cada vez que se
    abre el menu (productos por debajo de su minimo). Por eso no se pueden
    "borrar": el producto sigue bajo y la alerta volveria sola. Lo que se guarda
    aqui es el stock que tenia el producto cuando el usuario la leyo o la
    silencio, y la alerta reaparece solo si el stock baja de ese numero.

    Asi, silenciar deja de mostrar lo que uno ya sabe, pero un problema que
    empeora vuelve a avisar.
    """

    __tablename__ = "notificaciones_stock"

    producto_id: Mapped[int] = mapped_column(
        ForeignKey("productos.id", ondelete="CASCADE"), primary_key=True
    )
    # None = nunca se leyo / nunca se silencio.
    stock_al_leer: Mapped[int | None] = mapped_column(Integer, nullable=True)
    stock_al_silenciar: Mapped[int | None] = mapped_column(Integer, nullable=True)
    actualizada: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
