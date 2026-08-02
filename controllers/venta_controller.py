from datetime import date, datetime

from sqlalchemy.orm import joinedload

from database.db import SessionLocal
from models.asignacion import Asignacion, EstadoAsignacion
from models.asignacion_detalle import AsignacionDetalle
from models.venta import Venta, VentaDetalle, TipoPago
from models.deuda import Deuda, EstadoDeuda


def _periodo_actual() -> date:
    return date.today().replace(day=1)


def _rango_periodo():
    inicio = _periodo_actual()
    if inicio.month == 12:
        fin = inicio.replace(year=inicio.year + 1, month=1)
    else:
        fin = inicio.replace(month=inicio.month + 1)
    return inicio, fin


class VentaController:
    def productos_disponibles(self, empleado_id: int) -> list[dict]:
        """Mercancia que el vendedor todavia tiene en mano (asignada - vendida) en el periodo actual."""
        with SessionLocal() as session:
            asignacion = (
                session.query(Asignacion)
                .options(joinedload(Asignacion.detalles).joinedload(AsignacionDetalle.producto))
                .filter(Asignacion.empleado_id == empleado_id, Asignacion.periodo == _periodo_actual())
                .first()
            )
            if asignacion is None:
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

    def crear(self, empleado_id: int, cliente_id: int, tipo_pago: str, items: list[dict]) -> dict:
        if not items:
            return {"ok": False, "error": "La venta no tiene productos."}

        cantidades: dict[int, int] = {}
        for item in items:
            cantidad = int(item["cantidad"])
            if cantidad <= 0:
                return {"ok": False, "error": "Hay cantidades inválidas en la venta."}
            producto_id = int(item["producto_id"])
            cantidades[producto_id] = cantidades.get(producto_id, 0) + cantidad

        with SessionLocal() as session:
            asignacion = (
                session.query(Asignacion)
                .filter(Asignacion.empleado_id == empleado_id, Asignacion.periodo == _periodo_actual())
                .first()
            )
            if asignacion is None:
                return {"ok": False, "error": "Este vendedor no tiene mercancía asignada este periodo."}
            if asignacion.estado == EstadoAsignacion.CERRADA:
                return {"ok": False, "error": "La ruta de este vendedor ya está cerrada."}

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
                tipo_pago=TipoPago(tipo_pago),
            )
            session.add(venta)
            session.flush()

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

                if venta.tipo_pago == TipoPago.CREDITO:
                    session.add(
                        Deuda(
                            cliente_id=cliente_id,
                            empleado_id=empleado_id,
                            producto_id=producto_id,
                            asignacion_detalle_id=detalle.id,
                            cantidad=cantidad,
                            precio_unitario=precio_unitario,
                            fecha=date.today(),
                            estado=EstadoDeuda.PENDIENTE,
                        )
                    )

            session.commit()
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
                total_vendido += subtotal
                if v.tipo_pago == TipoPago.CONTADO:
                    total_cobrado += subtotal
                else:
                    total_credito += subtotal
                clientes.add(v.cliente_id)

            return {
                "numero_recibos": len(ventas),
                "total_vendido": total_vendido,
                "total_cobrado": total_cobrado,
                "total_credito": total_credito,
                "clientes_atendidos": len(clientes),
            }

    def listar_recibos(self, empleado_id: int) -> list[dict]:
        inicio, fin = _rango_periodo()
        with SessionLocal() as session:
            ventas = (
                session.query(Venta)
                .options(joinedload(Venta.detalles).joinedload(VentaDetalle.producto), joinedload(Venta.cliente))
                .filter(Venta.empleado_id == empleado_id, Venta.fecha >= inicio, Venta.fecha < fin)
                .order_by(Venta.fecha.desc())
                .all()
            )
            return [
                {
                    "id": v.id,
                    "cliente": v.cliente.nombre,
                    "fecha": v.fecha.strftime("%d/%m/%Y %H:%M"),
                    "tipo_pago": v.tipo_pago.value,
                    "total": sum(d.cantidad * d.precio_unitario for d in v.detalles),
                    "productos": [
                        {"nombre": d.producto.nombre, "cantidad": d.cantidad, "precio": d.precio_unitario}
                        for d in v.detalles
                    ],
                }
                for v in ventas
            ]
