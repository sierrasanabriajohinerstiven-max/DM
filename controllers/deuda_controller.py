from datetime import date, datetime, timedelta

from sqlalchemy.orm import joinedload

from config import EMPRESA, LEGAL_LISTADO_DEUDORES
from database.db import SessionLocal
from models.abono_cliente import AbonoCliente
from models.consecutivo import siguiente_numero_listado
from models.deuda import Deuda, EstadoDeuda
from models.cliente import Cliente
from models.historial import TipoAccionHistorial
from controllers.configuracion_controller import dias_plazo_fiado
from controllers.historial_controller import HistorialController
from utils.bloqueo_clientes import MENSAJE_BLOQUEO, clientes_bloqueados
from utils.numeros import dinero


def _formato_moneda(valor: float) -> str:
    return f"${valor:,.0f}".replace(",", ".")


def _pendiente(d: Deuda) -> float:
    return d.monto_pendiente


def _estado_plazo(dias: int) -> str:
    """Semaforo del renglon. Los cortes son los del formato impreso: rojo para lo
    que se vence esta semana, naranja para lo que aprieta, verde para lo que sobra."""
    if dias < 0:
        return "vencida"
    if dias <= 5:
        return "rojo"
    if dias <= 10:
        return "naranja"
    return "verde"


class DeudaController:
    def __init__(self):
        self.historial = HistorialController()

    def listar_deudores(self) -> list[dict]:
        """Clientes con al menos una deuda pendiente, con el monto total adeudado."""
        with SessionLocal() as session:
            deudas = (
                session.query(Deuda)
                .options(joinedload(Deuda.cliente))
                .filter(Deuda.estado == EstadoDeuda.PENDIENTE)
                .all()
            )

            hoy = date.today()
            por_cliente: dict[int, dict] = {}
            for d in deudas:
                info = por_cliente.setdefault(
                    d.cliente_id,
                    {
                        "id": d.cliente.id,
                        "nombre": d.cliente.nombre,
                        "telefono": d.cliente.telefono or "",
                        "identificacion": d.cliente.identificacion or "",
                        "monto": 0.0,
                        "dias_atraso": 0,
                    },
                )
                info["monto"] += _pendiente(d)
                if d.fecha:
                    info["dias_atraso"] = max(info["dias_atraso"], (hoy - d.fecha).days)

            # Un abono total puede dejar una linea en 0 sin haber pasado aun por
            # PAGADA si quedo un residuo de redondeo: se filtra por si acaso.
            deudores = [c for c in por_cliente.values() if c["monto"] > 0.01]
            # primero los más atrasados: es a quien hay que cobrarle
            return sorted(deudores, key=lambda c: (-c["dias_atraso"], c["nombre"]))

    def listar_deudas_por_cliente(self, cliente_id: int) -> list[dict]:
        """Deudas pendientes de un cliente, agrupadas por venta (cada venta = un
        grupo al que se le puede registrar un abono por separado)."""
        with SessionLocal() as session:
            deudas = (
                session.query(Deuda)
                .options(
                    joinedload(Deuda.producto),
                    joinedload(Deuda.venta),
                )
                .filter(Deuda.cliente_id == cliente_id, Deuda.estado == EstadoDeuda.PENDIENTE)
                .order_by(Deuda.fecha)
                .all()
            )

            grupos: dict[str, dict] = {}
            for d in deudas:
                clave = f"venta-{d.venta_id}" if d.venta_id is not None else f"deuda-{d.id}"
                grupo = grupos.setdefault(
                    clave,
                    {
                        "id": clave,
                        # Numero de la factura que se esta pagando. Sin el, al
                        # abonar no se sabe a cual de varias compras va la plata.
                        "numero": f"{d.venta.consecutivo:04d}" if d.venta and d.venta.consecutivo else "",
                        "numero_crudo": d.venta.consecutivo if d.venta else None,
                        "fecha": d.fecha.strftime("%d/%m/%Y"),
                        "vendedor": EMPRESA["nombre"],
                        "monto": 0.0,
                        "productos": [],
                    },
                )
                pendiente = _pendiente(d)
                if pendiente <= 0.01:
                    continue  # esta linea ya quedo cubierta por un abono anterior
                grupo["monto"] += pendiente
                grupo["productos"].append(
                    {
                        "nombre": d.producto.nombre,
                        "cantidad": d.cantidad,
                        "precio": d.precio_unitario,
                        "subtotal": pendiente,
                    }
                )

            # Un grupo puede quedar sin productos si todas sus lineas ya se abonaron
            # de forma dispareja (visible pero en 0): no tiene sentido mostrarlo.
            return sorted(
                (g for g in grupos.values() if g["productos"]), key=lambda g: g["fecha"]
            )

    def datos_listado_deudores(self) -> dict:
        """Listado de cartera para salir a cobrar, con la forma que espera la plantilla.

        Va un renglon por factura y no por cliente: quien cobra necesita saber cual
        factura le esta cobrando, no solo cuanto suma el cliente en total."""
        with SessionLocal() as session:
            consulta = (
                session.query(Deuda)
                .options(joinedload(Deuda.cliente), joinedload(Deuda.venta))
                .filter(Deuda.estado == EstadoDeuda.PENDIENTE)
            )

            grupos: dict[str, dict] = {}
            for d in consulta.order_by(Deuda.fecha, Deuda.id).all():
                pendiente = d.monto_pendiente
                if pendiente <= 0.01:
                    continue
                clave = f"venta-{d.venta_id}" if d.venta_id else f"deuda-{d.id}"
                grupo = grupos.setdefault(
                    clave,
                    {
                        "cliente_id": d.cliente_id,
                        "cliente": d.cliente.nombre,
                        "telefono": d.cliente.telefono or "",
                        "referencia": (
                            f"FV-{d.venta.consecutivo:04d}" if d.venta else f"D-{d.id:04d}"
                        ),
                        "fecha": d.fecha,
                        "monto": 0.0,
                    },
                )
                grupo["monto"] += pendiente

            hoy = date.today()
            # El vencimiento no se guarda, se calcula: cambiar el plazo mueve el de
            # todas las deudas, tambien las viejas. Es a proposito, porque el plazo
            # es una politica del negocio y no una condicion pactada venta por venta.
            plazo = dias_plazo_fiado(session)
            bloqueados = clientes_bloqueados(session, plazo)
            filas = []
            for i, g in enumerate(sorted(grupos.values(), key=lambda g: g["fecha"]), start=1):
                vence = g["fecha"] + timedelta(days=plazo)
                dias = (vence - hoy).days
                bloqueado = g["cliente_id"] in bloqueados
                filas.append(
                    {
                        "numero": i,
                        "cliente": g["cliente"],
                        "telefono": g["telefono"],
                        "referencia": g["referencia"],
                        "vencimiento": vence.strftime("%d/%m/%Y"),
                        # Negativo significa vencida; la plantilla lo pinta distinto.
                        "dias": dias,
                        "estado": _estado_plazo(dias),
                        "monto": round(g["monto"], 2),
                        "bloqueado": bloqueado,
                        # Va por renglon y no una nota al pie: quien cobra lee fila
                        # a fila, y el aviso tiene que estar donde esta el nombre.
                        "descripcion": MENSAJE_BLOQUEO if bloqueado else "",
                    }
                )

            numero = siguiente_numero_listado(session)
            session.commit()

            return {
                "ok": True,
                "empresa": EMPRESA,
                "legal": LEGAL_LISTADO_DEUDORES,
                "consecutivo": f"{numero:04d}",
                "fecha": {
                    "dia": f"{hoy.day:02d}",
                    "mes": f"{hoy.month:02d}",
                    "anio": str(hoy.year),
                },
                "zona": "",
                "vendedor": EMPRESA["nombre"],
                "total_clientes": len({g["cliente_id"] for g in grupos.values()}),
                "total_cartera": round(sum(f["monto"] for f in filas), 2),
                "observaciones": "Listado de clientes con saldo pendiente a la fecha.",
                "filas": filas,
            }

    def registrar_abono(
        self, cliente_id: int, grupo_id: str, monto: float, observaciones: str | None = None
    ) -> dict:
        """Abono de un cliente contra una venta especifica (un 'grupo' de los que
        arma listar_deudas_por_cliente). Se reparte entre las lineas de esa venta
        en el mismo orden en que se crearon."""
        monto = dinero(monto)
        if monto is None:
            return {"ok": False, "error": "El monto tiene que ser un número válido."}
        if monto <= 0:
            return {"ok": False, "error": "El monto debe ser mayor a cero."}

        with SessionLocal() as session:
            consulta = session.query(Deuda).filter(
                Deuda.cliente_id == cliente_id, Deuda.estado == EstadoDeuda.PENDIENTE
            )
            try:
                if grupo_id.startswith("venta-"):
                    consulta = consulta.filter(Deuda.venta_id == int(grupo_id.removeprefix("venta-")))
                elif grupo_id.startswith("deuda-"):
                    consulta = consulta.filter(Deuda.id == int(grupo_id.removeprefix("deuda-")))
                else:
                    raise ValueError(grupo_id)
            except ValueError:
                return {"ok": False, "error": "No se reconoce esa deuda."}

            lineas = consulta.order_by(Deuda.id).all()
            if not lineas:
                return {"ok": False, "error": "No se encontró esa deuda para este cliente."}

            pendiente_total = round(sum(_pendiente(d) for d in lineas), 2)
            if monto > pendiente_total + 0.01:
                return {
                    "ok": False,
                    "error": (
                        f"El abono supera lo pendiente de esa venta "
                        f"({_formato_moneda(pendiente_total)})."
                    ),
                }

            restante = monto
            hoy = date.today()
            for d in lineas:
                if restante <= 0.01:
                    break
                pendiente_linea = _pendiente(d)
                aplicar = min(restante, pendiente_linea)
                d.monto_pagado += aplicar
                restante -= aplicar
                if _pendiente(d) <= 0.01:
                    d.estado = EstadoDeuda.PAGADA
                    d.fecha_pago = hoy

            abono = AbonoCliente(
                cliente_id=cliente_id,
                venta_id=lineas[0].venta_id,
                fecha=datetime.now(),
                monto=monto,
                observaciones=(observaciones or "").strip() or None,
            )
            session.add(abono)

            nombre_cliente = session.get(Cliente, cliente_id).nombre
            cobrador = EMPRESA["nombre"]
            session.commit()
            abono_id = abono.id

        self.historial.registrar(
            TipoAccionHistorial.ABONO_CLIENTE,
            f"{nombre_cliente} abonó {_formato_moneda(monto)} a una deuda pendiente "
            f"— recibió {cobrador}",
            f"{nombre_cliente}, {cobrador}",
        )
        # El id vuelve para poder ofrecer el recibo apenas se registra.
        return {"ok": True, "abono_id": abono_id}

    def registrar_abono_general(
        self, cliente_id: int, monto: float, observaciones: str | None = None
    ) -> dict:
        """Abono rápido: se reparte entre TODAS las deudas del cliente, de la más
        vieja a la más nueva. Para el botón "Abonó" de la lista de Fiado, donde
        no hace falta elegir factura."""
        monto = dinero(monto)
        if monto is None:
            return {"ok": False, "error": "El monto tiene que ser un número válido."}
        if monto <= 0:
            return {"ok": False, "error": "El monto debe ser mayor a cero."}

        with SessionLocal() as session:
            lineas = (
                session.query(Deuda)
                .filter(Deuda.cliente_id == cliente_id,
                        Deuda.estado == EstadoDeuda.PENDIENTE)
                .order_by(Deuda.fecha, Deuda.id)
                .all()
            )
            if not lineas:
                return {"ok": False, "error": "Este cliente ya no debe nada."}

            pendiente_total = round(sum(_pendiente(d) for d in lineas), 2)
            if monto > pendiente_total + 0.01:
                return {
                    "ok": False,
                    "error": (f"El abono ({_formato_moneda(monto)}) supera lo que "
                              f"debe en total ({_formato_moneda(pendiente_total)})."),
                }

            restante = monto
            hoy = date.today()
            ventas_tocadas: set[int | None] = set()
            for d in lineas:
                if restante <= 0.01:
                    break
                aplicar = min(restante, _pendiente(d))
                d.monto_pagado += aplicar
                restante -= aplicar
                ventas_tocadas.add(d.venta_id)
                if _pendiente(d) <= 0.01:
                    d.estado = EstadoDeuda.PAGADA
                    d.fecha_pago = hoy

            # Si el abono repartio plata entre varias facturas no se le puede
            # atribuir a una sola: venta_id queda en None y el recibo habla de la
            # cuenta completa del cliente (ver ReciboController).
            abono = AbonoCliente(
                cliente_id=cliente_id,
                venta_id=next(iter(ventas_tocadas)) if len(ventas_tocadas) == 1 else None,
                fecha=datetime.now(),
                monto=monto,
                observaciones=(observaciones or "").strip() or None,
            )
            session.add(abono)
            nombre_cliente = session.get(Cliente, cliente_id).nombre
            cobrador = EMPRESA["nombre"]
            session.commit()
            abono_id = abono.id

        self.historial.registrar(
            TipoAccionHistorial.ABONO_CLIENTE,
            f"{nombre_cliente} abonó {_formato_moneda(monto)} a su cuenta — recibió {cobrador}",
            f"{nombre_cliente}, {cobrador}",
        )
        return {"ok": True, "abono_id": abono_id}
