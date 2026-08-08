from sqlalchemy import Integer, Float, ForeignKey, Boolean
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
    # Mercancia que el vendedor trajo de vuelta durante el ciclo, sin esperar al cierre.
    # Se acumula aparte en vez de restarse de lo recibido: el recibo que el vendedor
    # firmo dice una cantidad y tiene que seguir diciendo esa misma.
    cantidad_devuelta: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    sobrante_resuelto: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # Precio al que el vendedor recibio esta mercancia, promediado si se le entrego
    # en varias tandas a precios distintos. Se guarda aqui y no se lee de Producto
    # porque la deuda del vendedor no puede moverse cuando se cambia una lista de precios.
    precio_unitario: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    asignacion: Mapped["Asignacion"] = relationship(back_populates="detalles")
    producto: Mapped["Producto"] = relationship()
    deudas: Mapped[list["Deuda"]] = relationship(back_populates="asignacion_detalle")

    # Las tres medidas viven aqui y no en cada controlador. La formula estaba copiada
    # a mano en Ventas, Cierre y Cartera, y alcanzo con que una quedara desactualizada
    # para que dos pantallas mostraran cifras distintas del mismo vendedor.

    @property
    def cantidad_recibida(self) -> int:
        """Todo lo que se le entrego en el ciclo. Dato historico: no baja nunca."""
        return self.cantidad_nueva + self.cantidad_trasladada

    @property
    def cantidad_a_cargo(self) -> int:
        """De cuanto tiene que dar cuenta en este ciclo: lo recibido menos lo que
        devolvio en ruta.

        Lo vendido sigue contando: vender no salda nada, cambia producto por plata
        que todavia tiene que entregar. El sobrante tampoco se descuenta aqui, aunque
        ya haya vuelto al inventario, para que el cierre de un ciclo no cambie de
        cifras despues de firmado."""
        return self.cantidad_recibida - self.cantidad_devuelta

    @property
    def cantidad_disponible(self) -> int:
        """Lo que tiene fisicamente en la mano: lo unico que puede vender o devolver."""
        return (
            self.cantidad_recibida
            - self.cantidad_devuelta
            - self.cantidad_vendida
            - self.cantidad_sobrante
        )
