from datetime import date, datetime

from sqlalchemy.orm import joinedload

from database.db import SessionLocal
from models.asignacion import Asignacion, EstadoAsignacion
from models.asignacion_detalle import AsignacionDetalle
from models.cierre import Cierre
from models.deuda import Deuda, EstadoDeuda
from models.producto import Producto
from models.venta import Venta, TipoPago
from controllers.venta_controller import VentaController, _rango_periodo, _periodo_actual


class CierreController:
    def __init__(self):
        self.venta_controller = VentaController()

    def obtener_resumen(self, empleado_id: int) -> dict:
        with SessionLocal() as session:
            asignacion = (
                session.query(Asignacion)
                .options(joinedload(Asignacion.detalles).joinedload(AsignacionDetalle.producto))
                .filter(Asignacion.empleado_id == empleado_id, Asignacion.periodo == _periodo_actual())
                .first()
            )

            if asignacion is None:
                return {"existe_asignacion": False}

            entregada_valor = 0.0
            entregada_unidades = 0
            vendida_valor = 0.0
            vendida_unidades = 0
            devuelta_valor = 0.0
            devuelta_unidades = 0

            for d in asignacion.detalles:
                precio = d.producto.precio
                total = d.cantidad_nueva + d.cantidad_trasladada
                entregada_valor += total * precio
                entregada_unidades += total
                vendida_valor += d.cantidad_vendida * precio
                vendida_unidades += d.cantidad_vendida

                remanente = d.cantidad_sobrante if asignacion.estado == EstadoAsignacion.CERRADA else (
                    total - d.cantidad_vendida - d.cantidad_sobrante
                )
                devuelta_valor += remanente * precio
                devuelta_unidades += remanente

            inicio, fin = _rango_periodo()
            deudas = (
                session.query(Deuda)
                .options(joinedload(Deuda.cliente))
                .filter(
                    Deuda.empleado_id == empleado_id,
                    Deuda.estado == EstadoDeuda.PENDIENTE,
                    Deuda.fecha >= inicio,
                    Deuda.fecha < fin,
                )
                .all()
            )
            deudas_por_cliente: dict[int, dict] = {}
            for deuda in deudas:
                acumulado = deudas_por_cliente.setdefault(
                    deuda.cliente_id, {"cliente": deuda.cliente.nombre, "valor": 0.0}
                )
                acumulado["valor"] += deuda.cantidad * deuda.precio_unitario

            cierre = session.query(Cierre).filter(Cierre.asignacion_id == asignacion.id).first()

            return {
                "existe_asignacion": True,
                "estado_asignacion": asignacion.estado.value,
                "mercancia": {
                    "entregada_valor": entregada_valor,
                    "entregada_unidades": entregada_unidades,
                    "vendida_valor": vendida_valor,
                    "vendida_unidades": vendida_unidades,
                    "devuelta_valor": devuelta_valor,
                    "devuelta_unidades": devuelta_unidades,
                },
                "ventas": self.venta_controller.resumen_por_empleado(empleado_id),
                "deudas": {
                    "numero_clientes": len(deudas_por_cliente),
                    "valor_total": sum(v["valor"] for v in deudas_por_cliente.values()),
                    "clientes": list(deudas_por_cliente.values()),
                },
                "cierre": (
                    {
                        "fecha_hora": cierre.fecha_hora.strftime("%d/%m/%Y %H:%M"),
                        "efectivo_entregado": cierre.efectivo_entregado,
                        "transferencias": cierre.transferencias,
                        "observaciones": cierre.observaciones or "",
                    }
                    if cierre
                    else None
                ),
            }

    def guardar_cierre(self, empleado_id: int, datos: dict) -> dict:
        with SessionLocal() as session:
            asignacion = (
                session.query(Asignacion)
                .options(joinedload(Asignacion.detalles))
                .filter(Asignacion.empleado_id == empleado_id, Asignacion.periodo == _periodo_actual())
                .first()
            )
            if asignacion is None:
                return {"ok": False, "error": "Este vendedor no tiene mercancía asignada este periodo."}
            if asignacion.estado == EstadoAsignacion.CERRADA:
                return {"ok": False, "error": "La ruta de este vendedor ya fue cerrada."}

            cierre = Cierre(
                asignacion_id=asignacion.id,
                fecha_hora=datetime.now(),
                efectivo_entregado=float(datos.get("efectivo_entregado") or 0),
                transferencias=float(datos.get("transferencias") or 0),
                observaciones=(datos.get("observaciones") or "").strip() or None,
            )
            session.add(cierre)

            for d in asignacion.detalles:
                remanente = d.cantidad_nueva + d.cantidad_trasladada - d.cantidad_vendida - d.cantidad_sobrante
                if remanente > 0:
                    d.cantidad_sobrante += remanente
                    producto = session.get(Producto, d.producto_id)
                    if producto is not None:
                        producto.stock += remanente

            asignacion.estado = EstadoAsignacion.CERRADA
            session.commit()
            return {"ok": True}
