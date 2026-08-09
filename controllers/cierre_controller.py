from datetime import datetime

from sqlalchemy.orm import joinedload

from database.db import SessionLocal
from models.asignacion import Asignacion, EstadoAsignacion
from models.asignacion_detalle import AsignacionDetalle
from models.cierre import Cierre
from models.deuda import Deuda, EstadoDeuda
from models.empleado import Empleado
from models.abono_cliente import AbonoCliente
from models.venta import Venta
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
        sin_registrar = max(0, d.cantidad_disponible)
        sobrante_pendiente = 0 if d.sobrante_resuelto else d.cantidad_sobrante
        total += (sin_registrar + sobrante_pendiente) * d.precio_unitario
    return round(total, 2)


def _fiado_pendiente(session, empleado_id: int) -> tuple[float, list[dict]]:
    """Lo que los clientes de este vendedor le deben del periodo, por cliente."""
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
    por_cliente: dict[int, dict] = {}
    for deuda in deudas:
        acumulado = por_cliente.setdefault(
            deuda.cliente_id, {"cliente": deuda.cliente.nombre, "valor": 0.0}
        )
        acumulado["valor"] += deuda.monto_pendiente

    clientes = sorted(por_cliente.values(), key=lambda c: c["valor"], reverse=True)
    return round(sum(c["valor"] for c in clientes), 2), clientes


def cuentas_cierre(session, asignacion: Asignacion) -> dict:
    """La cuenta completa del cierre, en la forma en que se le explica al usuario.

    Una sola pregunta: de cuanto tiene que responder el vendedor, y con que lo
    respalda. La respuesta son tres cosas — plata que entrego, mercancia que
    todavia tiene, y fiados que sus clientes no han pagado.

    La usan la pantalla y el guardado del cierre, para que no puedan volver a
    contar historias distintas del mismo vendedor.
    """
    cuentas = cuentas_asignacion(asignacion)
    # De esto responde: lo que se le cargo menos lo que ya devolvio en ruta.
    # Es el saldo mas lo que ya abono, o sea la cuenta antes de pagar nada.
    responde_por = round(cuentas["recibido"] - cuentas["devuelto"], 2)

    entregado = cuentas["abonado"]
    mercancia = _valor_en_poder(asignacion)
    fiado, clientes = _fiado_pendiente(session, asignacion.empleado_id)
    respaldo = round(entregado + mercancia + fiado, 2)

    # Positiva: falta plata por aparecer. Negativa: entrego mas de lo que su
    # mercancia justifica, que en la practica son ventas que no se registraron.
    diferencia = round(responde_por - respaldo, 2)
    if diferencia > 1:
        estado = "falta"
    elif diferencia < -1:
        estado = "sobra"
    else:
        estado = "cuadra"

    return {
        "responde_por": responde_por,
        "entregado": entregado,
        "mercancia_en_poder": mercancia,
        "fiado_pendiente": fiado,
        "clientes_con_deuda": clientes,
        "respaldo": respaldo,
        "diferencia": diferencia,
        "estado": estado,
        "saldo_vendedor": cuentas["saldo"],
    }


def _movimiento_plata(session, asignacion: Asignacion) -> dict:
    """Plata que entro por esta mercancia, contra la que el vendedor entrego.

    Va atada a la asignacion y no al vendedor: si tiene varios ciclos, mezclarlos
    haria que el cierre de uno cargara con la plata de otro."""
    ventas = (
        session.query(Venta).filter(Venta.asignacion_id == asignacion.id).all()
    )
    cobrado_ventas = sum(
        (v.monto_efectivo or 0.0) + (v.monto_electronico or 0.0) for v in ventas
    )

    cobrado_abonos = 0.0
    if ventas:
        cobrado_abonos = sum(
            a.monto
            for a in session.query(AbonoCliente)
            .filter(AbonoCliente.venta_id.in_([v.id for v in ventas]))
            .all()
        )

    entregado = sum(e.monto for e in asignacion.entregas)
    cobrado = round(cobrado_ventas + cobrado_abonos, 2)
    return {
        "cobrado_ventas": round(cobrado_ventas, 2),
        "cobrado_abonos": round(cobrado_abonos, 2),
        "cobrado": cobrado,
        "entregado": round(entregado, 2),
        # Negativo: entrego plata que no sale de las ventas registradas.
        "en_poder": round(cobrado - entregado, 2),
    }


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
                # Lo que tiene a cargo, no lo que se le entrego: la mercancia que ya
                # devolvio durante el mes salio de sus cuentas y no entra a este cierre.
                total = d.cantidad_a_cargo
                entregada_valor += total * precio
                entregada_unidades += total
                vendida_valor += d.cantidad_vendida * precio
                vendida_unidades += d.cantidad_vendida

                remanente = d.cantidad_sobrante if asignacion.estado == EstadoAsignacion.CERRADA else (
                    d.cantidad_disponible
                )
                devuelta_valor += remanente * precio
                devuelta_unidades += remanente

            cuenta = cuentas_cierre(session, asignacion)
            cierre = session.query(Cierre).filter(Cierre.asignacion_id == asignacion.id).first()

            return {
                "existe_asignacion": True,
                "estado_asignacion": asignacion.estado.value,
                "cuenta": cuenta,
                "plata": _movimiento_plata(session, asignacion),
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
                    "numero_clientes": len(cuenta["clientes_con_deuda"]),
                    "valor_total": cuenta["fiado_pendiente"],
                    "clientes": cuenta["clientes_con_deuda"],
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

            # La misma funcion que alimenta la pantalla. Se calcula ANTES de mutar
            # nada, para poder rechazar el cierre sin dejar cambios a medias si
            # falta la explicacion de un faltante.
            cuenta = cuentas_cierre(session, asignacion)
            total_entregado = cuenta["entregado"]
            diferencia = cuenta["diferencia"]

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
                # cantidad_disponible ya descuenta lo devuelto durante el mes. Contarlo
                # aqui otra vez lo volveria sobrante y entraria al inventario dos veces.
                remanente = d.cantidad_disponible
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
