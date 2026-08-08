from datetime import date, datetime

from sqlalchemy.orm import joinedload

from config import EMPRESA
from database.db import SessionLocal
from models.abono_cliente import AbonoCliente
from models.deuda import Deuda, EstadoDeuda
from models.cliente import Cliente
from models.historial import TipoAccionHistorial
from controllers.historial_controller import HistorialController


def _formato_moneda(valor: float) -> str:
    return f"${valor:,.0f}".replace(",", ".")


def _pendiente(d: Deuda) -> float:
    return d.monto_pendiente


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

            por_cliente: dict[int, dict] = {}
            for d in deudas:
                info = por_cliente.setdefault(
                    d.cliente_id,
                    {
                        "id": d.cliente.id,
                        "nombre": d.cliente.nombre,
                        "telefono": d.cliente.telefono,
                        "identificacion": d.cliente.identificacion,
                        "monto": 0.0,
                    },
                )
                info["monto"] += _pendiente(d)

            # Un abono total puede dejar una linea en 0 sin haber pasado aun por
            # PAGADA si quedo un residuo de redondeo: se filtra por si acaso.
            deudores = [c for c in por_cliente.values() if c["monto"] > 0.01]
            return sorted(deudores, key=lambda c: c["nombre"])

    def listar_deudas_por_cliente(self, cliente_id: int) -> list[dict]:
        """Deudas pendientes de un cliente, agrupadas por venta (cada venta = un
        grupo al que se le puede registrar un abono por separado)."""
        with SessionLocal() as session:
            deudas = (
                session.query(Deuda)
                .options(joinedload(Deuda.empleado), joinedload(Deuda.producto))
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
                        "fecha": d.fecha.strftime("%d/%m/%Y"),
                        "vendedor": d.empleado.nombre if d.empleado else EMPRESA["nombre"],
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

    def registrar_abono(
        self, cliente_id: int, grupo_id: str, monto: float, observaciones: str | None = None
    ) -> dict:
        """Abono de un cliente contra una venta especifica (un 'grupo' de los que
        arma listar_deudas_por_cliente). Se reparte entre las lineas de esa venta
        en el mismo orden en que se crearon."""
        monto = float(monto)
        if monto <= 0:
            return {"ok": False, "error": "El monto debe ser mayor a cero."}

        with SessionLocal() as session:
            consulta = session.query(Deuda).filter(
                Deuda.cliente_id == cliente_id, Deuda.estado == EstadoDeuda.PENDIENTE
            )
            if grupo_id.startswith("venta-"):
                consulta = consulta.filter(Deuda.venta_id == int(grupo_id.removeprefix("venta-")))
            elif grupo_id.startswith("deuda-"):
                consulta = consulta.filter(Deuda.id == int(grupo_id.removeprefix("deuda-")))
            else:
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

            # Cobra quien hizo la venta; si no hubo vendedor, la venta fue directa
            # de la empresa y la plata entro a caja sin pasar por nadie.
            empleado_id = lineas[0].empleado_id
            session.add(
                AbonoCliente(
                    cliente_id=cliente_id,
                    empleado_id=empleado_id,
                    venta_id=lineas[0].venta_id,
                    fecha=datetime.now(),
                    monto=monto,
                    observaciones=(observaciones or "").strip() or None,
                )
            )

            nombre_cliente = session.get(Cliente, cliente_id).nombre
            cobrador = lineas[0].empleado.nombre if lineas[0].empleado else EMPRESA["nombre"]
            session.commit()

        self.historial.registrar(
            TipoAccionHistorial.ABONO_CLIENTE,
            f"{nombre_cliente} abonó {_formato_moneda(monto)} a una deuda pendiente "
            f"— recibió {cobrador}",
            f"{nombre_cliente}, {cobrador}",
        )
        return {"ok": True}
