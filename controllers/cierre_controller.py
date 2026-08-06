from datetime import datetime

from sqlalchemy.orm import joinedload

from database.db import SessionLocal
from models.asignacion import Asignacion, EstadoAsignacion
from models.asignacion_detalle import AsignacionDetalle
from models.cierre import Cierre
from models.deuda import Deuda, EstadoDeuda
from models.empleado import Empleado
from models.venta import Venta, TipoPago
from models.historial import TipoAccionHistorial
from controllers.venta_controller import VentaController, _rango_periodo, _periodo_actual
from controllers.historial_controller import HistorialController
from controllers.cartera_controller import cuentas_asignacion


def _formato_moneda(valor: float) -> str:
    return f"${valor:,.0f}".replace(",", ".")


def _asignacion_vigente(consulta):
    """El ciclo que le corresponde al cierre cuando el mes tiene varios.

    Se prefiere el que sigue abierto; si ya estan todos cerrados, el mas reciente.
    Antes se tomaba `.first()`, que devolvia un ciclo arbitrario: con dos ciclos en
    el mismo mes podia mostrar las cifras del equivocado, o rechazar el cierre de
    uno abierto porque el otro ya estaba cerrado."""
    asignaciones = consulta.order_by(Asignacion.id.desc()).all()
    if not asignaciones:
        return None
    abiertas = [a for a in asignaciones if a.estado == EstadoAsignacion.ABIERTA]
    return abiertas[0] if abiertas else asignaciones[0]


def _valor_en_poder(asignacion: Asignacion) -> float:
    """Mercancia que el vendedor todavia tiene fisicamente, valorada al precio al
    que la recibio: lo que no ha vendido, mas el sobrante que aun no ha devuelto.

    Explica la parte del saldo que no es plata perdida sino producto sin entregar."""
    total = 0.0
    for d in asignacion.detalles:
        recibido = d.cantidad_nueva + d.cantidad_trasladada
        sin_registrar = max(0, recibido - d.cantidad_vendida - d.cantidad_sobrante)
        sobrante_pendiente = 0 if d.sobrante_resuelto else d.cantidad_sobrante
        total += (sin_registrar + sobrante_pendiente) * d.precio_unitario
    return round(total, 2)


class CierreController:
    def __init__(self):
        self.venta_controller = VentaController()
        self.historial = HistorialController()

    def obtener_resumen(self, empleado_id: int) -> dict:
        with SessionLocal() as session:
            asignacion = _asignacion_vigente(
                session.query(Asignacion)
                .options(
                    joinedload(Asignacion.detalles).joinedload(AsignacionDetalle.producto),
                    joinedload(Asignacion.entregas),
                )
                .filter(Asignacion.empleado_id == empleado_id, Asignacion.periodo == _periodo_actual())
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
                precio = d.precio_unitario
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

            deudas_valor_total = sum(v["valor"] for v in deudas_por_cliente.values())
            total_entregado = sum(e.monto for e in asignacion.entregas)

            # El saldo sale de la misma funcion que usa Cartera, para que las dos
            # pantallas no puedan volver a dar cifras distintas del mismo vendedor.
            saldo_vendedor = cuentas_asignacion(asignacion)["saldo"]
            mercancia_en_poder = _valor_en_poder(asignacion)
            diferencia = round(saldo_vendedor - deudas_valor_total - mercancia_en_poder, 2)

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
                    "valor_total": deudas_valor_total,
                    "clientes": list(deudas_por_cliente.values()),
                },
                "validacion": {
                    "total_entregado": total_entregado,
                    "saldo_vendedor": saldo_vendedor,
                    "fiado_pendiente": deudas_valor_total,
                    "mercancia_en_poder": mercancia_en_poder,
                    # Plata que ya deberia estar entregada: lo que debe, quitando lo que
                    # le deben sus clientes y lo que aun esta representado en mercancia.
                    "diferencia": diferencia,
                    "hay_perdida": diferencia > 1,
                },
                "cierre": (
                    {
                        "fecha_hora": cierre.fecha_hora.strftime("%d/%m/%Y %H:%M"),
                        "observaciones": cierre.observaciones or "",
                    }
                    if cierre
                    else None
                ),
            }

    def guardar_cierre(self, empleado_id: int, datos: dict) -> dict:
        with SessionLocal() as session:
            asignacion = _asignacion_vigente(
                session.query(Asignacion)
                .options(joinedload(Asignacion.detalles), joinedload(Asignacion.entregas))
                .filter(Asignacion.empleado_id == empleado_id, Asignacion.periodo == _periodo_actual())
            )
            if asignacion is None:
                return {"ok": False, "error": "Este vendedor no tiene mercancía asignada este periodo."}
            if asignacion.estado == EstadoAsignacion.CERRADA:
                return {"ok": False, "error": "El mes de este vendedor ya fue cerrado."}

            observaciones = (datos.get("observaciones") or "").strip() or None

            # Se calcula la diferencia ANTES de mutar nada, para poder rechazar el cierre
            # sin dejar cambios a medias si falta la explicacion de una perdida.
            entregada_valor = 0.0
            devuelta_valor = 0.0
            for d in asignacion.detalles:
                precio = d.precio_unitario
                entregada_valor += (d.cantidad_nueva + d.cantidad_trasladada) * precio
                remanente = d.cantidad_nueva + d.cantidad_trasladada - d.cantidad_vendida - d.cantidad_sobrante
                devuelta_valor += (d.cantidad_sobrante + max(0, remanente)) * precio

            total_entregado = sum(e.monto for e in asignacion.entregas)

            inicio, fin = _rango_periodo()
            deudas = (
                session.query(Deuda)
                .filter(
                    Deuda.empleado_id == empleado_id,
                    Deuda.estado == EstadoDeuda.PENDIENTE,
                    Deuda.fecha >= inicio,
                    Deuda.fecha < fin,
                )
                .all()
            )
            deuda_valor_total = sum(d.cantidad * d.precio_unitario for d in deudas)
            # Mismo criterio que en obtener_resumen y que en Cartera.
            saldo_vendedor = cuentas_asignacion(asignacion)["saldo"]
            diferencia = round(
                saldo_vendedor - deuda_valor_total - _valor_en_poder(asignacion), 2
            )

            if diferencia > 1 and not observaciones:
                return {
                    "ok": False,
                    "error": (
                        f"Hay una diferencia de {_formato_moneda(diferencia)} sin explicar. "
                        "Describe en observaciones por qué no se completó el monto antes de cerrar el mes."
                    ),
                }

            cierre = Cierre(
                asignacion_id=asignacion.id,
                fecha_hora=datetime.now(),
                observaciones=observaciones,
            )
            session.add(cierre)

            for d in asignacion.detalles:
                remanente = d.cantidad_nueva + d.cantidad_trasladada - d.cantidad_vendida - d.cantidad_sobrante
                if remanente > 0:
                    # El sobrante queda registrado pero NO vuelve al inventario todavia: al asignarle
                    # mercancia de nuevo a este vendedor se le preguntara si la pasa a la nueva ruta
                    # o la envia al inventario (ver AsignacionController.resolver_sobrantes).
                    d.cantidad_sobrante += remanente

            asignacion.estado = EstadoAsignacion.CERRADA
            nombre_empleado = session.get(Empleado, empleado_id).nombre

            session.commit()

        detalle_perdida = f" — ⚠ diferencia sin explicar: {_formato_moneda(diferencia)}" if diferencia > 1 else ""
        self.historial.registrar(
            TipoAccionHistorial.CIERRE,
            f"Se hizo cierre mensual a {nombre_empleado} (entregado: {_formato_moneda(total_entregado)}){detalle_perdida}",
            nombre_empleado,
        )
        return {"ok": True}
