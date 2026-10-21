"""Movimientos de inventario.

Todo cambio de stock pasa por `registrar_movimiento`. Esa es la regla que hace
util al libro: si el stock se pudiera tocar por fuera, la suma de los movimientos
dejaria de explicar el stock actual y una diferencia seria imposible de auditar.
"""

from datetime import datetime

from sqlalchemy import func
from sqlalchemy.orm import joinedload

from database.db import SessionLocal
from models.movimiento_inventario import MovimientoInventario, TipoMovimiento
from models.producto import Producto
from models.historial import TipoAccionHistorial
from controllers.historial_controller import HistorialController
from utils.numeros import cantidad as _cantidad_valida

# Diferencia de stock que se considera ruido de punto flotante, no un descuadre.
TOLERANCIA_STOCK = 0.0001

ETIQUETAS_MOVIMIENTO = {
    TipoMovimiento.PRODUCCION: "Producción",
    TipoMovimiento.SALIDA_VENTA: "Venta directa",
    TipoMovimiento.AJUSTE: "Ajuste",
    TipoMovimiento.DEVOLUCION: "Devolución",
}


def registrar_movimiento(
    session,
    producto: Producto,
    tipo: TipoMovimiento,
    cantidad: int,
    motivo: str | None = None,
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
    )
    session.add(movimiento)
    return movimiento


class InventarioController:
    def __init__(self):
        self.historial = HistorialController()

    # ------------------------------------------------------------- entradas

    def registrar_produccion(self, producto_id: int, cantidad: float, motivo: str | None) -> dict:
        """Entrada de producto fabricado o comprado por la empresa."""
        cantidad = _cantidad_valida(cantidad)
        if not cantidad:   # None (no es un numero usable) o 0
            return {"ok": False, "error": "La cantidad debe ser un número mayor a cero."}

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
            f"Entró mercancía: {cantidad:g} de {nombre} (quedan {stock:g})",
            nombre,
        )
        return {"ok": True, "stock": stock}

    def registrar_ajuste(self, producto_id: int, stock_real: float, motivo: str) -> dict:
        """Corrige el stock a lo que hay de verdad, dejando dicho por que.

        Reemplaza a la edicion directa del stock: el ajuste queda en el libro y
        la diferencia se puede rastrear despues."""
        stock_real = _cantidad_valida(stock_real)
        if stock_real is None:
            return {"ok": False, "error": "El stock tiene que ser un número, y no puede ser negativo."}

        motivo = (motivo or "").strip()
        if not motivo:
            return {"ok": False, "error": "Explica el motivo del ajuste."}

        with SessionLocal() as session:
            producto = session.get(Producto, producto_id)
            if producto is None:
                return {"ok": False, "error": "No se encontró el producto."}

            diferencia = stock_real - producto.stock
            if abs(diferencia) <= TOLERANCIA_STOCK:
                return {"ok": False, "error": "Ese ya es el stock actual del producto."}

            registrar_movimiento(session, producto, TipoMovimiento.AJUSTE, diferencia, motivo)
            nombre = producto.nombre
            session.commit()

        signo = "+" if diferencia > 0 else ""
        self.historial.registrar(
            TipoAccionHistorial.AJUSTE_INVENTARIO,
            f"Ajuste de {nombre}: {signo}{diferencia:g} (queda en {stock_real:g}) — {motivo}",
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
            # Una sola consulta agrupada: antes se hacia una por producto (con 5.000
            # productos y 100.000 movimientos tardaba 42 s).
            sumas = dict(
                session.query(
                    MovimientoInventario.producto_id, func.sum(MovimientoInventario.cantidad)
                ).group_by(MovimientoInventario.producto_id)
            )
            descuadrados = []
            for producto in session.query(Producto).order_by(Producto.nombre).all():
                suma = float(sumas.get(producto.id) or 0.0)
                # Con fracciones (0.1 + 0.2 ...) la suma en float nunca es exacta:
                # se tolera la misma holgura que usa la venta al validar el stock.
                if abs(suma - producto.stock) > TOLERANCIA_STOCK:
                    descuadrados.append(
                        {
                            "producto": producto.nombre,
                            "stock": producto.stock,
                            "suma_movimientos": suma,
                            "diferencia": producto.stock - suma,
                        }
                    )
            return descuadrados
