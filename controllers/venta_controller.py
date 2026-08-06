from datetime import date, datetime

from sqlalchemy.orm import joinedload

from database.db import SessionLocal
from models.asignacion import Asignacion, EstadoAsignacion
from models.asignacion_detalle import AsignacionDetalle
from models.cliente import Cliente
from models.empleado import Empleado
from models.venta import Venta, VentaDetalle, TipoPago
from models.deuda import Deuda, EstadoDeuda
from models.historial import TipoAccionHistorial
from controllers.historial_controller import HistorialController


def _periodo_actual() -> date:
    return date.today().replace(day=1)


def _formato_moneda(valor: float) -> str:
    return f"${valor:,.0f}".replace(",", ".")


def _rango_periodo():
    inicio = _periodo_actual()
    if inicio.month == 12:
        fin = inicio.replace(year=inicio.year + 1, month=1)
    else:
        fin = inicio.replace(month=inicio.month + 1)
    return inicio, fin


class VentaController:
    def __init__(self):
        self.historial = HistorialController()

    def productos_disponibles(self, empleado_id: int) -> list[dict]:
        """Mercancia que el vendedor todavia tiene en mano (asignada - vendida) en el periodo actual."""
        with SessionLocal() as session:
            asignacion = (
                session.query(Asignacion)
                .options(joinedload(Asignacion.detalles).joinedload(AsignacionDetalle.producto))
                .filter(Asignacion.empleado_id == empleado_id, Asignacion.periodo == _periodo_actual())
                .first()
            )
            if asignacion is None or asignacion.estado == EstadoAsignacion.CERRADA:
                return []
            resultado = []
            for d in asignacion.detalles:
                disponible = d.cantidad_nueva + d.cantidad_trasladada - d.cantidad_vendida - d.cantidad_sobrante
                if disponible > 0:
                    resultado.append(
                        {
                            "producto_id": d.producto_id,
                            "nombre": d.producto.nombre,
                            "precio": d.producto.precio,
                            "disponible": disponible,
                        }
                    )
            return resultado

    def crear(
        self,
        empleado_id: int,
        cliente_id: int,
        monto_efectivo: float,
        monto_electronico: float,
        items: list[dict],
    ) -> dict:
        if not items:
            return {"ok": False, "error": "La venta no tiene productos."}

        monto_efectivo = max(0.0, float(monto_efectivo))
        monto_electronico = max(0.0, float(monto_electronico))

        cantidades: dict[int, int] = {}
        for item in items:
            cantidad = int(item["cantidad"])
            if cantidad <= 0:
                return {"ok": False, "error": "Hay cantidades inválidas en la venta."}
            producto_id = int(item["producto_id"])
            cantidades[producto_id] = cantidades.get(producto_id, 0) + cantidad

        total_venta = sum(float(item["precio_unitario"]) * int(item["cantidad"]) for item in items)
        recibido = monto_efectivo + monto_electronico
        if recibido > total_venta + 0.01:
            return {"ok": False, "error": "El monto recibido no puede ser mayor al total de la venta."}
        pendiente = max(0.0, total_venta - recibido)

        with SessionLocal() as session:
            asignacion = (
                session.query(Asignacion)
                .filter(Asignacion.empleado_id == empleado_id, Asignacion.periodo == _periodo_actual())
                .first()
            )
            if asignacion is None:
                return {"ok": False, "error": "Este vendedor no tiene mercancía asignada este periodo."}
            if asignacion.estado == EstadoAsignacion.CERRADA:
                return {"ok": False, "error": "El mes de este vendedor ya fue cerrado."}

            detalles_por_producto = {d.producto_id: d for d in asignacion.detalles}

            for producto_id, cantidad in cantidades.items():
                detalle = detalles_por_producto.get(producto_id)
                disponible = (
                    (detalle.cantidad_nueva + detalle.cantidad_trasladada - detalle.cantidad_vendida - detalle.cantidad_sobrante)
                    if detalle
                    else 0
                )
                if cantidad > disponible:
                    nombre = detalle.producto.nombre if detalle else "el producto"
                    return {
                        "ok": False,
                        "error": f"No hay suficiente mercancía de {nombre} en poder del vendedor. Disponible: {disponible}.",
                    }

            venta = Venta(
                empleado_id=empleado_id,
                cliente_id=cliente_id,
                fecha=datetime.now(),
                tipo_pago=TipoPago.CONTADO if pendiente <= 0.01 else TipoPago.CREDITO,
                monto_efectivo=monto_efectivo,
                monto_electronico=monto_electronico,
            )
            session.add(venta)
            session.flush()

            fraccion_pendiente = (pendiente / total_venta) if total_venta > 0 else 0.0

            for item in items:
                producto_id = int(item["producto_id"])
                cantidad = int(item["cantidad"])
                precio_unitario = float(item["precio_unitario"])

                session.add(
                    VentaDetalle(
                        venta_id=venta.id,
                        producto_id=producto_id,
                        cantidad=cantidad,
                        precio_unitario=precio_unitario,
                    )
                )
                detalle = detalles_por_producto[producto_id]
                detalle.cantidad_vendida += cantidad

                pendiente_linea = round(cantidad * precio_unitario * fraccion_pendiente)
                if pendiente_linea > 0:
                    session.add(
                        Deuda(
                            cliente_id=cliente_id,
                            empleado_id=empleado_id,
                            producto_id=producto_id,
                            asignacion_detalle_id=detalle.id,
                            venta_id=venta.id,
                            cantidad=cantidad,
                            precio_unitario=pendiente_linea / cantidad,
                            fecha=date.today(),
                            estado=EstadoDeuda.PENDIENTE,
                        )
                    )

            nombre_empleado = session.get(Empleado, empleado_id).nombre
            nombre_cliente = session.get(Cliente, cliente_id).nombre

            session.commit()

        if pendiente <= 0.01:
            detalle_pago = "pagó todo"
        elif recibido <= 0.01:
            detalle_pago = "no pagó nada"
        else:
            detalle_pago = f"pagó {_formato_moneda(recibido)}, quedó debiendo {_formato_moneda(pendiente)}"
        self.historial.registrar(
            TipoAccionHistorial.VENTA,
            f"{nombre_empleado} le vendió a {nombre_cliente} ({_formato_moneda(total_venta)}) — {detalle_pago}",
            f"{nombre_empleado}, {nombre_cliente}",
        )
        return {"ok": True}

    def resumen_por_empleado(self, empleado_id: int) -> dict:
        inicio, fin = _rango_periodo()
        with SessionLocal() as session:
            ventas = (
                session.query(Venta)
                .options(joinedload(Venta.detalles))
                .filter(Venta.empleado_id == empleado_id, Venta.fecha >= inicio, Venta.fecha < fin)
                .all()
            )
            total_vendido = 0.0
            total_cobrado = 0.0
            total_credito = 0.0
            clientes = set()
            for v in ventas:
                subtotal = sum(d.cantidad * d.precio_unitario for d in v.detalles)
                recibido = v.monto_efectivo + v.monto_electronico
                total_vendido += subtotal
                total_cobrado += recibido
                total_credito += max(0.0, subtotal - recibido)
                clientes.add(v.cliente_id)

            return {
                "numero_ventas": len(ventas),
                "total_vendido": total_vendido,
                "total_cobrado": total_cobrado,
                "total_credito": total_credito,
                "clientes_atendidos": len(clientes),
            }
