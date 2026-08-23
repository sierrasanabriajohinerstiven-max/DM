"""Movimientos de inventario.

Todo cambio de stock pasa por `registrar_movimiento`. Esa es la regla que hace
util al libro: si el stock se pudiera tocar por fuera, la suma de los movimientos
dejaria de explicar el stock actual y una diferencia seria imposible de auditar.
"""

from datetime import datetime

from sqlalchemy.orm import joinedload

from database.db import SessionLocal
from models.movimiento_inventario import MovimientoInventario, TipoMovimiento
from models.producto import Producto
from models.historial import TipoAccionHistorial
from controllers.historial_controller import HistorialController

ETIQUETAS_MOVIMIENTO = {
    TipoMovimiento.PRODUCCION: "Producción",
    TipoMovimiento.SALIDA_ASIGNACION: "Salida a vendedor",
    TipoMovimiento.SALIDA_VENTA: "Venta directa",
    TipoMovimiento.DEVOLUCION: "Devolución",
    TipoMovimiento.AJUSTE: "Ajuste",
}


def registrar_movimiento(
    session,
    producto: Producto,
    tipo: TipoMovimiento,
    cantidad: int,
    motivo: str | None = None,
    asignacion_id: int | None = None,
) -> MovimientoInventario:
    """Aplica el cambio al stock y deja constancia, en una sola operacion.

    `cantidad` va con signo: positiva si entra al inventario, negativa si sale.
    """
    producto.stock += cantidad
    movimiento = MovimientoInventario(
        producto_id=producto.id,
        tipo=tipo,
        cantidad=cantidad,
        stock_resultante=producto.stock,
        fecha=datetime.now(),
        motivo=(motivo or "").strip() or None,
        asignacion_id=asignacion_id,
    )
    session.add(movimiento)
    return movimiento


class InventarioController:
    def __init__(self):
        self.historial = HistorialController()

    # ------------------------------------------------------------- entradas

    def registrar_produccion(self, producto_id: int, cantidad: float, motivo: str | None) -> dict:
        """Entrada de producto fabricado o comprado por la empresa."""
        cantidad = float(cantidad)
        if cantidad <= 0:
            return {"ok": False, "error": "La cantidad debe ser mayor a cero."}

        with SessionLocal() as session:
            producto = session.get(Producto, producto_id)
            if producto is None:
                return {"ok": False, "error": "No se encontró el producto."}

            registrar_movimiento(
                session, producto, TipoMovimiento.PRODUCCION, cantidad, motivo
            )
            nombre, stock = producto.nombre, producto.stock
            session.commit()

        self.historial.registrar(
            TipoAccionHistorial.PRODUCCION,
            f"Se produjeron {cantidad} unidades de {nombre} (quedan {stock})",
            nombre,
        )
        return {"ok": True, "stock": stock}

    def registrar_ajuste(self, producto_id: int, stock_real: float, motivo: str) -> dict:
        """Corrige el stock a lo que hay de verdad, dejando dicho por que.

        Reemplaza a la edicion directa del stock: el ajuste queda en el libro y
        la diferencia se puede rastrear despues."""
        stock_real = float(stock_real)
        if stock_real < 0:
            return {"ok": False, "error": "El stock no puede ser negativo."}

        motivo = (motivo or "").strip()
        if not motivo:
            return {"ok": False, "error": "Explica el motivo del ajuste."}

        with SessionLocal() as session:
            producto = session.get(Producto, producto_id)
            if producto is None:
                return {"ok": False, "error": "No se encontró el producto."}

            diferencia = stock_real - producto.stock
            if diferencia == 0:
                return {"ok": False, "error": "Ese ya es el stock actual del producto."}

            registrar_movimiento(session, producto, TipoMovimiento.AJUSTE, diferencia, motivo)
            nombre = producto.nombre
            session.commit()

        signo = "+" if diferencia > 0 else ""
        self.historial.registrar(
            TipoAccionHistorial.AJUSTE_INVENTARIO,
            f"Ajuste de inventario en {nombre}: {signo}{diferencia} unidades ({motivo})",
            nombre,
        )
        return {"ok": True, "diferencia": diferencia, "stock": stock_real}

    # ------------------------------------------------------------- consulta

    def listar_movimientos(self, producto_id: int | None = None) -> list[dict]:
        with SessionLocal() as session:
            consulta = session.query(MovimientoInventario).options(
                joinedload(MovimientoInventario.producto)
            )
            if producto_id:
                consulta = consulta.filter(MovimientoInventario.producto_id == int(producto_id))

            movimientos = consulta.order_by(
                MovimientoInventario.fecha.desc(), MovimientoInventario.id.desc()
            ).all()

            return [
                {
                    "id": m.id,
                    "producto_id": m.producto_id,
                    "producto": m.producto.nombre if m.producto else "",
                    "codigo": m.producto.codigo if m.producto else "",
                    "tipo": m.tipo.value,
                    "tipo_etiqueta": ETIQUETAS_MOVIMIENTO[m.tipo],
                    "cantidad": m.cantidad,
                    "stock_resultante": m.stock_resultante,
                    "fecha": m.fecha.strftime("%d/%m/%Y %H:%M"),
                    "motivo": m.motivo or "",
                }
                for m in movimientos
            ]

    def verificar_cuadre(self) -> list[dict]:
        """Productos cuyo stock no coincide con la suma de sus movimientos.

        Si algo aparece aqui es que se movio el stock por fuera del libro."""
        with SessionLocal() as session:
            descuadrados = []
            for producto in session.query(Producto).order_by(Producto.nombre).all():
                suma = sum(
                    m.cantidad
                    for m in session.query(MovimientoInventario).filter(
                        MovimientoInventario.producto_id == producto.id
                    )
                )
                if suma != producto.stock:
                    descuadrados.append(
                        {
                            "producto": producto.nombre,
                            "stock": producto.stock,
                            "suma_movimientos": suma,
                            "diferencia": producto.stock - suma,
                        }
                    )
            return descuadrados
