"""Devoluciones y anulaciones de ventas.

La factura emitida no se toca: una devolucion es un documento aparte, con su propio
numero de la serie de recibos. Las reglas (que se decidieron de forma conservadora
porque el programa no tenia ninguna politica) estan descritas en tests/devoluciones.py
y en docs/devoluciones.md:

  - solo se devuelve lo vendido, por linea y descontando lo ya devuelto;
  - se valora a precio de la factura;
  - el valor baja PRIMERO la deuda que el cliente todavia tiene de esa factura y lo
    que sobra es un reembolso (dinero a devolverle), que se registra pero no mueve
    la caja;
  - la mercancia vuelve al inventario salvo que llegue danada;
  - anular es devolver todo lo que quede;
  - todo en una sola transaccion, con su numero y su entrada en el historial.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import func
from sqlalchemy.orm import joinedload

from controllers.historial_controller import HistorialController
from controllers.inventario_controller import registrar_movimiento
from database.db import SessionLocal
from models.consecutivo import siguiente_numero
from models.deuda import Deuda, EstadoDeuda
from models.devolucion import Devolucion, DevolucionDetalle, TipoDevolucion
from models.historial import TipoAccionHistorial
from models.movimiento_inventario import TipoMovimiento
from models.recibo import Recibo, TipoRecibo
from models.venta import Venta, VentaDetalle
from utils.numeros import LIMITE_CANTIDAD, en_rango

# Diferencia de cantidad que se considera ruido de punto flotante.
_TOLERANCIA = 1e-9
_MAX_MOTIVO = 300


def _formato_moneda(valor: float) -> str:
    return f"${valor:,.0f}".replace(",", ".")


def _devuelto_por_linea(session, venta_id: int) -> dict[int, float]:
    filas = (
        session.query(DevolucionDetalle.venta_detalle_id, func.sum(DevolucionDetalle.cantidad))
        .join(Devolucion, Devolucion.id == DevolucionDetalle.devolucion_id)
        .filter(Devolucion.venta_id == venta_id)
        .group_by(DevolucionDetalle.venta_detalle_id)
        .all()
    )
    return {detalle_id: float(suma or 0.0) for detalle_id, suma in filas}


def _error(texto: str) -> dict:
    return {"ok": False, "error": texto}


class DevolucionController:
    def __init__(self):
        self.historial = HistorialController()

    # ------------------------------------------------------------------ consulta

    def disponible(self, venta_id: int) -> dict:
        """Lo que se puede devolver de una venta, linea por linea, y su estado
        ('normal', 'parcial' si ya se devolvio algo, 'anulada' si todo)."""
        with SessionLocal() as session:
            venta = (
                session.query(Venta)
                .options(
                    joinedload(Venta.detalles).joinedload(VentaDetalle.producto),
                    joinedload(Venta.cliente),
                )
                .filter(Venta.id == venta_id)
                .first()
            )
            if venta is None:
                return _error("No se encontró la venta.")

            devuelto = _devuelto_por_linea(session, venta.id)
            deuda_pendiente = round(sum(
                max(0.0, d.monto_pendiente)
                for d in session.query(Deuda).filter(
                    Deuda.venta_id == venta.id, Deuda.estado == EstadoDeuda.PENDIENTE)
            ), 2)
            lineas = []
            for d in sorted(venta.detalles, key=lambda x: x.id):
                ya = devuelto.get(d.id, 0.0)
                libre = max(0.0, d.cantidad - ya)
                lineas.append({
                    "venta_detalle_id": d.id,
                    "producto_id": d.producto_id,
                    "producto": d.producto.nombre if d.producto else "",
                    "cantidad": d.cantidad,
                    "presentacion_nombre": d.presentacion_nombre or "",
                    "factor": d.factor_presentacion,
                    "precio_unitario": d.precio_unitario,
                    "devuelto": ya,
                    "disponible": libre if libre > _TOLERANCIA else 0.0,
                    "valor_disponible": round(libre * d.precio_unitario, 2) if libre > _TOLERANCIA else 0.0,
                })

            if all(ln["disponible"] == 0.0 for ln in lineas) and lineas:
                estado = "anulada"
            elif any(ln["devuelto"] > _TOLERANCIA for ln in lineas):
                estado = "parcial"
            else:
                estado = "normal"
            return {
                "ok": True,
                "venta": {
                    "id": venta.id,
                    "consecutivo": venta.consecutivo,
                    "fecha": venta.fecha.strftime("%d/%m/%Y %H:%M"),
                    "cliente": venta.cliente.nombre,
                },
                "estado": estado,
                # Lo que el cliente todavia debe de esta factura: lo que una devolucion
                # bajaria antes de convertirse en reembolso.
                "deuda_pendiente": deuda_pendiente,
                "total": round(sum(d.cantidad * d.precio_unitario for d in venta.detalles), 2),
                "devuelto_valor": round(sum(ln["devuelto"] * ln["precio_unitario"] for ln in lineas), 2),
                "lineas": lineas,
            }

    def listar(self, venta_id: int | None = None) -> list[dict]:
        with SessionLocal() as session:
            consulta = session.query(Devolucion).options(
                joinedload(Devolucion.venta).joinedload(Venta.cliente)
            )
            if venta_id is not None:
                consulta = consulta.filter(Devolucion.venta_id == venta_id)
            return [
                {
                    "id": d.id,
                    "consecutivo": d.consecutivo,
                    "numero": f"{d.consecutivo:04d}",
                    "venta_id": d.venta_id,
                    "factura": f"{d.venta.consecutivo:04d}",
                    "cliente": d.venta.cliente.nombre,
                    "fecha": d.fecha.strftime("%d/%m/%Y %H:%M"),
                    "tipo": d.tipo.value,
                    "motivo": d.motivo,
                    "valor": d.valor,
                    "aplicado_a_deuda": d.aplicado_a_deuda,
                    "reembolso": d.reembolso,
                    "reingresa_stock": d.reingresa_stock,
                }
                for d in consulta.order_by(Devolucion.id.desc()).all()
            ]

    # ------------------------------------------------------------------ acciones

    def anular(self, venta_id: int, motivo: str, reingresa_stock: bool = True) -> dict:
        """Devuelve todo lo que quede por devolver de la venta."""
        info = self.disponible(venta_id)
        if not info.get("ok"):
            return info
        if info["estado"] == "anulada":
            return _error("Esa venta ya está anulada: no queda nada por devolver.")
        pedido = [
            {"venta_detalle_id": ln["venta_detalle_id"], "cantidad": ln["disponible"]}
            for ln in info["lineas"] if ln["disponible"] > 0
        ]
        return self.devolver(venta_id, pedido, motivo, reingresa_stock)

    def devolver(self, venta_id: int, lineas: list[dict], motivo: str,
                 reingresa_stock: bool = True) -> dict:
        """Devuelve cantidades de lineas de una venta.

        `lineas` = [{"venta_detalle_id": id, "cantidad": n}, ...] con la cantidad en la
        misma unidad de la linea (si se vendieron 2 canastillas, 1 es una canastilla).
        La misma linea repetida se suma."""
        motivo = (motivo or "").strip() if isinstance(motivo, str) else ""
        if not motivo:
            return _error("Explica el motivo de la devolución.")
        if len(motivo) > _MAX_MOTIVO:
            return _error(f"El motivo es demasiado largo (máximo {_MAX_MOTIVO} letras).")

        pedido: dict[int, float] = {}
        if not isinstance(lineas, (list, tuple)) or not lineas:
            return _error("No se indicó qué se devuelve.")
        for item in lineas:
            try:
                detalle_id = int(item["venta_detalle_id"])
            except (KeyError, TypeError, ValueError):
                return _error("Hay una línea de la devolución sin producto válido.")
            cantidad = en_rango(item.get("cantidad"), 0.0, LIMITE_CANTIDAD)
            if not cantidad:
                return _error("Las cantidades a devolver tienen que ser números mayores a cero.")
            pedido[detalle_id] = pedido.get(detalle_id, 0.0) + cantidad

        with SessionLocal() as session:
            venta = (
                session.query(Venta)
                .options(joinedload(Venta.detalles), joinedload(Venta.cliente))
                .filter(Venta.id == venta_id)
                .first()
            )
            if venta is None:
                return _error("No se encontró la venta.")

            por_id = {d.id: d for d in venta.detalles}
            devuelto = _devuelto_por_linea(session, venta.id)
            for detalle_id, cantidad in pedido.items():
                detalle = por_id.get(detalle_id)
                if detalle is None:
                    return _error("Una de las líneas no pertenece a esa venta.")
                libre = detalle.cantidad - devuelto.get(detalle_id, 0.0)
                if libre <= _TOLERANCIA:
                    return _error("Esa venta ya está anulada o ese producto ya se devolvió completo.")
                if cantidad > libre + _TOLERANCIA:
                    return _error(
                        f"No se puede devolver más de lo vendido: quedan {libre:g} por devolver de "
                        f"«{detalle.producto.nombre if detalle.producto else 'ese producto'}»."
                    )

            ahora = datetime.now()
            siguiente = siguiente_numero(session)
            devolucion = Devolucion(
                consecutivo=siguiente, venta_id=venta.id, fecha=ahora, tipo=TipoDevolucion.PARCIAL,
                motivo=motivo, valor=0.0, aplicado_a_deuda=0.0, reembolso=0.0,
                reingresa_stock=bool(reingresa_stock),
            )
            session.add(devolucion)
            session.flush()

            valor = 0.0
            for detalle_id, cantidad in sorted(pedido.items()):
                detalle = por_id[detalle_id]
                libre = detalle.cantidad - devuelto.get(detalle_id, 0.0)
                cantidad = min(cantidad, libre)          # absorbe el ruido de punto flotante
                base = cantidad * detalle.factor_presentacion
                valor += cantidad * detalle.precio_unitario
                session.add(DevolucionDetalle(
                    devolucion_id=devolucion.id, venta_detalle_id=detalle.id,
                    producto_id=detalle.producto_id, cantidad=cantidad, cantidad_base=base,
                    precio_unitario=detalle.precio_unitario,
                ))
                if reingresa_stock:
                    registrar_movimiento(
                        session, detalle.producto, TipoMovimiento.DEVOLUCION, base,
                        f"Devolución de la factura N.º {venta.consecutivo:04d}",
                    )
                devuelto[detalle_id] = devuelto.get(detalle_id, 0.0) + cantidad
            valor = round(valor, 2)

            # El valor baja primero lo que el cliente aun debe de ESTA factura.
            restante, aplicado = valor, 0.0
            deudas = (
                session.query(Deuda)
                .filter(Deuda.venta_id == venta.id, Deuda.estado == EstadoDeuda.PENDIENTE)
                .order_by(Deuda.id)
                .all()
            )
            for deuda in deudas:
                if restante <= 0.005:
                    break
                pendiente = deuda.monto_pendiente
                if pendiente <= 0.01:
                    continue
                parte = min(restante, pendiente)
                deuda.monto_devuelto = (deuda.monto_devuelto or 0.0) + parte
                restante -= parte
                aplicado += parte
                if deuda.monto_pendiente <= 0.01:
                    deuda.estado = EstadoDeuda.PAGADA
                    deuda.fecha_pago = date.today()
            aplicado = round(aplicado, 2)
            reembolso = round(max(0.0, valor - aplicado), 2)

            completa = all(
                d.cantidad - devuelto.get(d.id, 0.0) <= _TOLERANCIA for d in venta.detalles
            )
            devolucion.tipo = TipoDevolucion.TOTAL if completa else TipoDevolucion.PARCIAL
            devolucion.valor, devolucion.aplicado_a_deuda, devolucion.reembolso = valor, aplicado, reembolso

            session.add(Recibo(
                numero=siguiente, tipo=TipoRecibo.DEVOLUCION, fecha=ahora,
                descripcion=f"Devolución de la factura N.º {venta.consecutivo:04d}",
                devolucion_id=devolucion.id,
            ))

            cliente, factura, tipo = venta.cliente.nombre, venta.consecutivo, devolucion.tipo.value
            devolucion_id = devolucion.id
            session.commit()

        partes = [f"{_formato_moneda(aplicado)} a su deuda"] if aplicado > 0.005 else []
        if reembolso > 0.005:
            partes.append(f"{_formato_moneda(reembolso)} por devolverle")
        texto = (
            f"{'Anulación' if tipo == 'total' else 'Devolución'} de la factura N.º {factura:04d} de "
            f"{cliente} ({_formato_moneda(valor)})" + (f": {', '.join(partes)}" if partes else "")
            + f" — {motivo}"
        )
        self.historial.registrar(TipoAccionHistorial.DEVOLUCION, texto[:300], cliente[:300])
        return {
            "ok": True, "devolucion_id": devolucion_id, "consecutivo": siguiente, "tipo": tipo,
            "valor": valor, "aplicado_a_deuda": aplicado, "reembolso": reembolso,
        }
