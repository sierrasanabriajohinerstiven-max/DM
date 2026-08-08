"""Cartera: lo que los vendedores le deben al propietario.

La mercancia se le entrega al vendedor a credito, asi que la deuda nace en el
momento de la entrega y no cuando vende. El saldo de un ciclo es:

    mercancia recibida - abonos entregados - mercancia devuelta

Las deudas que los clientes tienen con el vendedor NO descuentan de este saldo:
fiar es decision del vendedor y el riesgo corre por su cuenta.
"""

from datetime import datetime

from sqlalchemy import func
from sqlalchemy.orm import joinedload

from database.db import SessionLocal
from models.abono_cliente import AbonoCliente
from models.asignacion import Asignacion, EstadoAsignacion
from models.asignacion_detalle import AsignacionDetalle
from models.deuda import Deuda, EstadoDeuda
from models.empleado import Empleado
from models.entrega_dinero import EntregaDinero
from models.venta import Venta
from models.historial import TipoAccionHistorial
from controllers.historial_controller import HistorialController
from utils.fechas import nombre_periodo as _nombre_periodo, etiquetas_de_ciclos


def _formato_moneda(valor: float) -> str:
    return f"${valor:,.0f}".replace(",", ".")


def cuentas_asignacion(asignacion: Asignacion) -> dict:
    """Los tres numeros de un ciclo: recibido, devuelto y el saldo que queda."""
    recibido = 0.0
    devuelto = 0.0

    for d in asignacion.detalles:
        recibido += d.cantidad_recibida * d.precio_unitario
        # Lo que trajo de vuelta durante el ciclo ya salio del inventario del vendedor
        # y volvio al de la empresa, asi que abona de inmediato.
        devuelto += d.cantidad_devuelta * d.precio_unitario
        # El sobrante, en cambio, solo abona cuando ya se resolvio: mientras siga
        # pendiente, la mercancia continua en manos del vendedor y por tanto la debe.
        if d.sobrante_resuelto:
            devuelto += d.cantidad_sobrante * d.precio_unitario

    abonado = sum(e.monto for e in asignacion.entregas)

    return {
        "recibido": round(recibido, 2),
        "abonado": round(abonado, 2),
        "devuelto": round(devuelto, 2),
        "saldo": round(recibido - abonado - devuelto, 2),
    }


def cobros_por_empleado(session) -> dict[int, dict]:
    """Plata que cada vendedor ha recibido de los clientes, por los dos caminos
    en que la recibe: lo que le pagan en el momento de la venta y lo que le
    abonan despues sobre un fiado.

    No entra en el saldo de mercancia: el vendedor debe por lo que recibio, no
    por lo que vendio. Sirve para saber cuanta plata de la empresa lleva encima
    y todavia no ha ido a entregar."""
    cobros: dict[int, dict] = {}

    ventas = (
        session.query(
            Venta.empleado_id,
            func.sum(Venta.monto_efectivo + Venta.monto_electronico),
        )
        .filter(Venta.empleado_id.isnot(None))
        .group_by(Venta.empleado_id)
        .all()
    )
    for empleado_id, total in ventas:
        cobros.setdefault(empleado_id, {"ventas": 0.0, "abonos": 0.0})["ventas"] = float(total or 0)

    abonos = (
        session.query(AbonoCliente.empleado_id, func.sum(AbonoCliente.monto))
        .filter(AbonoCliente.empleado_id.isnot(None))
        .group_by(AbonoCliente.empleado_id)
        .all()
    )
    for empleado_id, total in abonos:
        cobros.setdefault(empleado_id, {"ventas": 0.0, "abonos": 0.0})["abonos"] = float(total or 0)

    return cobros


class CarteraController:
    def __init__(self):
        self.historial = HistorialController()

    def cuenta_dinero(self, empleado_id: int) -> dict:
        """Detalle de la plata que un vendedor cobró y de la que ya entregó.

        Las dos listas van completas para poder revisarlas: el numero de arriba
        no sirve de nada si no se puede ver de donde sale."""
        with SessionLocal() as session:
            empleado = session.get(Empleado, empleado_id)
            if empleado is None:
                return {"ok": False, "error": "No se encontró el vendedor."}

            movimientos = []
            cobrado_ventas = 0.0
            for v in (
                session.query(Venta)
                .options(joinedload(Venta.cliente))
                .filter(Venta.empleado_id == empleado_id)
                .all()
            ):
                monto = (v.monto_efectivo or 0.0) + (v.monto_electronico or 0.0)
                if monto <= 0:
                    continue
                cobrado_ventas += monto
                movimientos.append(
                    {
                        "tipo": "venta",
                        "fecha": v.fecha,
                        "monto": monto,
                        "detalle": f"Venta a {v.cliente.nombre}",
                        "consecutivo": v.consecutivo,
                    }
                )

            cobrado_abonos = 0.0
            for a in (
                session.query(AbonoCliente)
                .options(joinedload(AbonoCliente.cliente))
                .filter(AbonoCliente.empleado_id == empleado_id)
                .all()
            ):
                cobrado_abonos += a.monto
                movimientos.append(
                    {
                        "tipo": "abono",
                        "fecha": a.fecha,
                        "monto": a.monto,
                        "detalle": f"Abono de {a.cliente.nombre}",
                        "consecutivo": None,
                    }
                )

            entregado = 0.0
            entregas = []
            for e in (
                session.query(EntregaDinero)
                .join(Asignacion)
                .filter(Asignacion.empleado_id == empleado_id)
                .all()
            ):
                entregado += e.monto
                entregas.append(
                    {
                        "fecha": e.fecha.strftime("%d/%m/%Y %H:%M"),
                        "monto": e.monto,
                        "observaciones": e.observaciones or "",
                    }
                )

            movimientos.sort(key=lambda m: m["fecha"], reverse=True)
            entregas.sort(key=lambda e: e["fecha"], reverse=True)

            cobrado = cobrado_ventas + cobrado_abonos
            return {
                "ok": True,
                "vendedor": {"id": empleado.id, "nombre": empleado.nombre},
                "cobrado_ventas": round(cobrado_ventas, 2),
                "cobrado_abonos": round(cobrado_abonos, 2),
                "cobrado": round(cobrado, 2),
                "entregado": round(entregado, 2),
                # Negativo significa que entregó más de lo que el sistema tiene
                # registrado como cobrado: casi siempre son ventas sin registrar.
                "en_poder": round(cobrado - entregado, 2),
                "cobros": [
                    {**m, "fecha": m["fecha"].strftime("%d/%m/%Y %H:%M")} for m in movimientos
                ],
                "entregas": entregas,
            }

    def resumen_vendedores(self) -> list[dict]:
        """Todos los vendedores con su saldo corrido, arrastrando ciclos anteriores."""
        with SessionLocal() as session:
            empleados = session.query(Empleado).order_by(Empleado.nombre).all()

            asignaciones = (
                session.query(Asignacion)
                .options(
                    joinedload(Asignacion.detalles),
                    joinedload(Asignacion.entregas),
                )
                .all()
            )

            por_empleado: dict[int, dict] = {}
            for a in asignaciones:
                cuentas = cuentas_asignacion(a)
                acumulado = por_empleado.setdefault(
                    a.empleado_id, {"recibido": 0.0, "abonado": 0.0, "devuelto": 0.0, "ciclos": 0}
                )
                acumulado["recibido"] += cuentas["recibido"]
                acumulado["abonado"] += cuentas["abonado"]
                acumulado["devuelto"] += cuentas["devuelto"]
                acumulado["ciclos"] += 1

            # Lo que le deben al vendedor sus propios clientes: no baja su saldo,
            # pero explica por que todavia no ha podido abonar.
            fiado_por_empleado: dict[int, float] = {}
            for deuda in (
                session.query(Deuda).filter(Deuda.estado == EstadoDeuda.PENDIENTE).all()
            ):
                fiado_por_empleado[deuda.empleado_id] = (
                    fiado_por_empleado.get(deuda.empleado_id, 0.0) + deuda.monto_pendiente
                )

            cobros = cobros_por_empleado(session)

            resultado = []
            for e in empleados:
                acumulado = por_empleado.get(
                    e.id, {"recibido": 0.0, "abonado": 0.0, "devuelto": 0.0, "ciclos": 0}
                )
                saldo = acumulado["recibido"] - acumulado["abonado"] - acumulado["devuelto"]
                cobro = cobros.get(e.id, {"ventas": 0.0, "abonos": 0.0})
                cobrado = cobro["ventas"] + cobro["abonos"]
                resultado.append(
                    {
                        "id": e.id,
                        "nombre": e.nombre,
                        "telefono": e.telefono,
                        "activo": e.activo,
                        "ciclos": acumulado["ciclos"],
                        "recibido": round(acumulado["recibido"], 2),
                        "abonado": round(acumulado["abonado"], 2),
                        "devuelto": round(acumulado["devuelto"], 2),
                        "saldo": round(saldo, 2),
                        "fiado_a_clientes": round(fiado_por_empleado.get(e.id, 0.0), 2),
                        "cobrado": round(cobrado, 2),
                        # Plata de la empresa que el vendedor todavia no ha entregado.
                        # Va aparte del saldo: son dos cuentas distintas del mismo
                        # vendedor y mezclarlas es lo que hace que ninguna cuadre.
                        "en_poder": round(cobrado - acumulado["abonado"], 2),
                    }
                )

            return resultado

    def estado_cuenta(self, empleado_id: int) -> dict:
        """Ciclo por ciclo de un vendedor, del mas reciente al mas antiguo."""
        with SessionLocal() as session:
            empleado = session.get(Empleado, empleado_id)
            if empleado is None:
                return {"ok": False, "error": "No se encontró el vendedor."}

            asignaciones = (
                session.query(Asignacion)
                .options(
                    joinedload(Asignacion.detalles).joinedload(AsignacionDetalle.producto),
                    joinedload(Asignacion.entregas),
                )
                .filter(Asignacion.empleado_id == empleado_id)
                .order_by(Asignacion.id)
                .all()
            )

            # Se numeran en orden cronologico y luego se muestran del mas reciente al mas viejo.
            etiquetas = etiquetas_de_ciclos([(a.id, a.periodo) for a in asignaciones])
            asignaciones = list(reversed(asignaciones))

            ciclos = []
            totales = {"recibido": 0.0, "abonado": 0.0, "devuelto": 0.0}

            for a in asignaciones:
                cuentas = cuentas_asignacion(a)
                for clave in totales:
                    totales[clave] += cuentas[clave]

                ciclos.append(
                    {
                        "asignacion_id": a.id,
                        "periodo": etiquetas[a.id],
                        "creada": a.fecha_creacion.strftime("%d/%m/%Y") if a.fecha_creacion else "",
                        "estado": a.estado.value,
                        "cerrada": a.estado == EstadoAsignacion.CERRADA,
                        **cuentas,
                        "productos": [
                            {
                                "nombre": d.producto.nombre,
                                "codigo": d.producto.codigo,
                                "cantidad": d.cantidad_recibida,
                                "precio_unitario": d.precio_unitario,
                                "valor": round(d.cantidad_recibida * d.precio_unitario, 2),
                                "vendida": d.cantidad_vendida,
                                "devuelta": d.cantidad_devuelta,
                                "sobrante": d.cantidad_sobrante,
                            }
                            for d in a.detalles
                            if d.cantidad_recibida > 0
                        ],
                        "abonos": [
                            {
                                "id": e.id,
                                "fecha": e.fecha.strftime("%d/%m/%Y %H:%M"),
                                "monto": e.monto,
                                "observaciones": e.observaciones or "",
                            }
                            for e in sorted(a.entregas, key=lambda e: e.fecha, reverse=True)
                        ],
                    }
                )

            return {
                "ok": True,
                "vendedor": {"id": empleado.id, "nombre": empleado.nombre, "telefono": empleado.telefono},
                "ciclos": ciclos,
                "totales": {
                    "recibido": round(totales["recibido"], 2),
                    "abonado": round(totales["abonado"], 2),
                    "devuelto": round(totales["devuelto"], 2),
                    "saldo": round(
                        totales["recibido"] - totales["abonado"] - totales["devuelto"], 2
                    ),
                },
            }

    def registrar_abono(
        self, empleado_id: int, asignacion_id: int, monto: float, observaciones: str | None
    ) -> dict:
        """Abono del vendedor contra un ciclo de mercancia concreto."""
        monto = float(monto)
        if monto <= 0:
            return {"ok": False, "error": "El monto debe ser mayor a cero."}

        with SessionLocal() as session:
            asignacion = (
                session.query(Asignacion)
                .options(joinedload(Asignacion.detalles), joinedload(Asignacion.entregas))
                .filter(Asignacion.id == asignacion_id, Asignacion.empleado_id == empleado_id)
                .first()
            )
            if asignacion is None:
                return {"ok": False, "error": "Ese ciclo de mercancía no es de este vendedor."}

            cuentas = cuentas_asignacion(asignacion)
            if monto > cuentas["saldo"] + 0.01:
                return {
                    "ok": False,
                    "error": (
                        f"El abono supera el saldo de ese ciclo "
                        f"({_formato_moneda(cuentas['saldo'])}). Aplícalo a otro mes o corrige el monto."
                    ),
                }

            session.add(
                EntregaDinero(
                    asignacion_id=asignacion.id,
                    fecha=datetime.now(),
                    monto=monto,
                    observaciones=(observaciones or "").strip() or None,
                )
            )
            nombre_empleado = session.get(Empleado, empleado_id).nombre
            periodo = _nombre_periodo(asignacion.periodo)
            session.commit()

        self.historial.registrar(
            TipoAccionHistorial.ENTREGA_DINERO,
            f"{nombre_empleado} abonó {_formato_moneda(monto)} a la mercancía de {periodo}",
            nombre_empleado,
        )
        return {"ok": True}
