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
from models.entrega_mercancia import EntregaMercancia
from models.venta import Venta
from models.historial import TipoAccionHistorial
from controllers.historial_controller import HistorialController
from config import EMPRESA as _EMPRESA
from utils.fechas import nombre_periodo as _nombre_periodo, etiquetas_de_ciclos

EMPRESA_NOMBRE = _EMPRESA["nombre"]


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
                                # A que factura fue. Los abonos viejos no apuntan a
                                # ninguna: se hicieron contra el ciclo completo.
                                "factura": self._rotulo_factura(e),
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

    def facturas_pendientes(self) -> dict:
        """Todo lo que esta sin pagar, por documento y no por persona.

        Dos deudas distintas: la del vendedor, que responde por la mercancia que
        recibio, y la del cliente, que compro fiado. Se miran juntas porque la
        pregunta de todos los dias es la misma: que falta por cobrar.
        """
        with SessionLocal() as session:
            entregas = (
                session.query(EntregaMercancia)
                .options(
                    joinedload(EntregaMercancia.movimientos),
                    joinedload(EntregaMercancia.asignacion).joinedload(Asignacion.empleado),
                )
                .order_by(EntregaMercancia.fecha.desc())
                .all()
            )
            abonado = self._abonado_por_entrega(session, [e.id for e in entregas])

            vendedores = []
            for e in entregas:
                valor = round(sum(m.cantidad * m.precio_unitario for m in e.movimientos), 2)
                pendiente = round(valor - abonado.get(e.id, 0.0), 2)
                if pendiente <= 0.01:
                    continue
                vendedores.append(
                    {
                        "entrega_id": e.id,
                        "numero": f"{e.consecutivo:04d}" if e.consecutivo else "",
                        "numero_crudo": e.consecutivo,
                        "fecha": e.fecha.strftime("%d/%m/%Y"),
                        "persona": e.asignacion.empleado.nombre,
                        "periodo": _nombre_periodo(e.asignacion.periodo),
                        "valor": valor,
                        "abonado": round(abonado.get(e.id, 0.0), 2),
                        "pendiente": pendiente,
                    }
                )

            # Del lado del cliente la deuda vive linea por linea; la factura es la
            # venta que las agrupa.
            deudas = (
                session.query(Deuda)
                .options(
                    joinedload(Deuda.cliente),
                    joinedload(Deuda.empleado),
                    joinedload(Deuda.venta),
                )
                .filter(Deuda.estado == EstadoDeuda.PENDIENTE)
                .all()
            )
            por_venta: dict = {}
            for d in deudas:
                pendiente = round(d.cantidad * d.precio_unitario - d.monto_pagado, 2)
                if pendiente <= 0.01:
                    continue
                clave = d.venta_id if d.venta_id is not None else f"deuda-{d.id}"
                fila = por_venta.setdefault(
                    clave,
                    {
                        "venta_id": d.venta_id,
                        "numero": f"{d.venta.consecutivo:04d}" if d.venta and d.venta.consecutivo else "",
                        "numero_crudo": d.venta.consecutivo if d.venta else None,
                        "fecha": d.fecha.strftime("%d/%m/%Y"),
                        "persona": d.cliente.nombre,
                        "vendedor": d.empleado.nombre if d.empleado else EMPRESA_NOMBRE,
                        "valor": 0.0,
                        "abonado": 0.0,
                        "pendiente": 0.0,
                    },
                )
                fila["valor"] += d.cantidad * d.precio_unitario
                fila["abonado"] += d.monto_pagado
                fila["pendiente"] += pendiente

            clientes = sorted(
                (
                    {**f, "valor": round(f["valor"], 2), "abonado": round(f["abonado"], 2),
                     "pendiente": round(f["pendiente"], 2)}
                    for f in por_venta.values()
                ),
                key=lambda f: f["fecha"],
                reverse=True,
            )

            return {
                "vendedores": vendedores,
                "clientes": clientes,
                "total_vendedores": round(sum(f["pendiente"] for f in vendedores), 2),
                "total_clientes": round(sum(f["pendiente"] for f in clientes), 2),
            }

    @staticmethod
    def _rotulo_factura(entrega_dinero: EntregaDinero) -> str:
        entrega = entrega_dinero.entrega
        if entrega is None:
            return "Al mes completo"
        if entrega.consecutivo:
            return f"Factura N.º {entrega.consecutivo:04d}"
        return f"Entrega del {entrega.fecha.strftime('%d/%m/%Y')}"

    def facturas_para_abono(self, empleado_id: int) -> list[dict]:
        """Facturas de entrega del vendedor con lo que queda por pagar de cada una.

        Es lo que se le ofrece al elegir a que abonar: el vendedor paga contra el
        papel que firmo, no contra el saldo del mes.
        """
        with SessionLocal() as session:
            entregas = (
                session.query(EntregaMercancia)
                .options(
                    joinedload(EntregaMercancia.movimientos),
                    joinedload(EntregaMercancia.asignacion),
                )
                .join(Asignacion, EntregaMercancia.asignacion_id == Asignacion.id)
                .filter(Asignacion.empleado_id == empleado_id)
                .order_by(EntregaMercancia.fecha.desc(), EntregaMercancia.id.desc())
                .all()
            )
            if not entregas:
                return []

            abonado = self._abonado_por_entrega(session, [e.id for e in entregas])

            facturas = []
            for e in entregas:
                valor = round(sum(m.cantidad * m.precio_unitario for m in e.movimientos), 2)
                if valor <= 0:
                    continue
                pagado = abonado.get(e.id, 0.0)
                facturas.append(
                    {
                        "entrega_id": e.id,
                        "asignacion_id": e.asignacion_id,
                        # Vacio significa que nadie la ha impreso todavia.
                        "numero": f"{e.consecutivo:04d}" if e.consecutivo else "",
                        "numero_crudo": e.consecutivo,
                        "fecha": e.fecha.strftime("%d/%m/%Y"),
                        "periodo": _nombre_periodo(e.asignacion.periodo),
                        "valor": valor,
                        "abonado": round(pagado, 2),
                        "pendiente": round(valor - pagado, 2),
                    }
                )
            return facturas

    @staticmethod
    def _abonado_por_entrega(session, entrega_ids: list[int]) -> dict[int, float]:
        if not entrega_ids:
            return {}
        filas = (
            session.query(EntregaDinero.entrega_id, func.sum(EntregaDinero.monto))
            .filter(EntregaDinero.entrega_id.in_(entrega_ids))
            .group_by(EntregaDinero.entrega_id)
            .all()
        )
        return {entrega_id: float(total or 0) for entrega_id, total in filas}

    def registrar_abono(
        self, empleado_id: int, entrega_id: int, monto: float, observaciones: str | None
    ) -> dict:
        """Abono del vendedor contra una factura de entrega concreta."""
        monto = float(monto)
        if monto <= 0:
            return {"ok": False, "error": "El monto debe ser mayor a cero."}

        with SessionLocal() as session:
            entrega = (
                session.query(EntregaMercancia)
                .options(joinedload(EntregaMercancia.movimientos))
                .filter(EntregaMercancia.id == entrega_id)
                .first()
            )
            if entrega is None:
                return {"ok": False, "error": "No se encontró esa factura."}

            asignacion = (
                session.query(Asignacion)
                .options(joinedload(Asignacion.detalles), joinedload(Asignacion.entregas))
                .filter(
                    Asignacion.id == entrega.asignacion_id,
                    Asignacion.empleado_id == empleado_id,
                )
                .first()
            )
            if asignacion is None:
                return {"ok": False, "error": "Esa factura no es de este vendedor."}

            valor = round(sum(m.cantidad * m.precio_unitario for m in entrega.movimientos), 2)
            pagado = self._abonado_por_entrega(session, [entrega.id]).get(entrega.id, 0.0)
            pendiente = round(valor - pagado, 2)
            rotulo = (
                f"N.º {entrega.consecutivo:04d}" if entrega.consecutivo
                else f"del {entrega.fecha.strftime('%d/%m/%Y')}"
            )
            if monto > pendiente + 0.01:
                return {
                    "ok": False,
                    "error": (
                        f"El abono supera lo pendiente de la factura {rotulo} "
                        f"({_formato_moneda(pendiente)})."
                    ),
                }

            # La mercancia devuelta descuenta del ciclo, no de una factura: cuando
            # un producto vuelve no dice de que entrega salio. Sin este segundo
            # tope, pagar cada factura entera despues de devolver dejaria al
            # vendedor pagando mas de lo que en realidad debe.
            saldo_ciclo = cuentas_asignacion(asignacion)["saldo"]
            if monto > saldo_ciclo + 0.01:
                return {
                    "ok": False,
                    "error": (
                        f"El abono supera el saldo del vendedor en ese mes "
                        f"({_formato_moneda(saldo_ciclo)}), que ya bajó por mercancía devuelta."
                    ),
                }

            abono = EntregaDinero(
                asignacion_id=asignacion.id,
                entrega_id=entrega.id,
                fecha=datetime.now(),
                monto=monto,
                observaciones=(observaciones or "").strip() or None,
            )
            session.add(abono)
            nombre_empleado = session.get(Empleado, empleado_id).nombre
            session.commit()
            abono_id = abono.id

        self.historial.registrar(
            TipoAccionHistorial.ENTREGA_DINERO,
            f"{nombre_empleado} abonó {_formato_moneda(monto)} a la factura {rotulo}",
            nombre_empleado,
        )
        # El id vuelve para poder ofrecer el recibo apenas se registra.
        return {"ok": True, "abono_id": abono_id}
