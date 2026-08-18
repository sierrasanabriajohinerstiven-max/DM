import calendar
from datetime import date, datetime, timedelta

from sqlalchemy.orm import joinedload

from database.db import SessionLocal
from models.asignacion import Asignacion
from models.asignacion_detalle import AsignacionDetalle
from models.asignacion_movimiento import AsignacionMovimiento
from models.cierre import Cierre
from models.deuda import Deuda
from models.entrega_dinero import EntregaDinero
from models.entrega_mercancia import EntregaMercancia


def _rotulo_factura(entrega: EntregaMercancia | None) -> str:
    """Como se nombra la factura a la que fue el abono.

    Igual que en cartera: por su numero si ya se emitio, por su fecha si todavia
    no, y «al mes completo» para los abonos viejos, de cuando se pagaba contra el
    ciclo entero y no contra un papel concreto.
    """
    if entrega is None:
        return "Al mes completo"
    if entrega.consecutivo:
        return f"Factura N.º {entrega.consecutivo:04d}"
    return f"Entrega del {entrega.fecha.strftime('%d/%m/%Y')}"


class CalendarioController:
    def resumen_mes(self, anio: int, mes: int, empleado_id: int | None = None) -> dict:
        """Por dia del mes: cuantas asignaciones y cierres hubo (para pintar los puntos).

        Si se pasa empleado_id, solo cuenta los movimientos de ese vendedor.
        """
        inicio = date(anio, mes, 1)
        ultimo_dia = calendar.monthrange(anio, mes)[1]
        fin = date(anio, mes, ultimo_dia) + timedelta(days=1)
        inicio_dt = datetime.combine(inicio, datetime.min.time())
        fin_dt = datetime.combine(fin, datetime.min.time())

        resumen: dict[str, dict] = {}

        def marcar(fecha, clave):
            llave = fecha.isoformat()
            dia = resumen.setdefault(llave, {"asignaciones": 0, "cierres": 0, "abonos": 0})
            dia[clave] += 1

        with SessionLocal() as session:
            movimientos_q = (
                session.query(AsignacionMovimiento)
                .join(Asignacion, AsignacionMovimiento.asignacion_id == Asignacion.id)
                .filter(AsignacionMovimiento.fecha >= inicio_dt, AsignacionMovimiento.fecha < fin_dt)
            )
            cierres_q = (
                session.query(Cierre)
                .join(Asignacion, Cierre.asignacion_id == Asignacion.id)
                .filter(Cierre.fecha_hora >= inicio_dt, Cierre.fecha_hora < fin_dt)
            )
            abonos_q = (
                session.query(EntregaDinero)
                .join(Asignacion, EntregaDinero.asignacion_id == Asignacion.id)
                .filter(EntregaDinero.fecha >= inicio_dt, EntregaDinero.fecha < fin_dt)
            )

            if empleado_id is not None:
                movimientos_q = movimientos_q.filter(Asignacion.empleado_id == empleado_id)
                cierres_q = cierres_q.filter(Asignacion.empleado_id == empleado_id)
                abonos_q = abonos_q.filter(Asignacion.empleado_id == empleado_id)

            for m in movimientos_q:
                marcar(m.fecha.date(), "asignaciones")

            for c in cierres_q:
                marcar(c.fecha_hora.date(), "cierres")

            # Un dia en que solo hubo un abono tambien es un dia con actividad:
            # sin este punto el calendario lo dejaba apagado y no se podia abrir.
            for a in abonos_q:
                marcar(a.fecha.date(), "abonos")

        return resumen

    def detalle_dia(self, fecha_iso: str, empleado_id: int | None = None) -> dict:
        """Movimientos de un dia. Si se pasa empleado_id, solo los de ese vendedor."""
        fecha = date.fromisoformat(fecha_iso)
        inicio_dt = datetime.combine(fecha, datetime.min.time())
        fin_dt = inicio_dt + timedelta(days=1)

        with SessionLocal() as session:
            movimientos_q = (
                session.query(AsignacionMovimiento)
                .join(Asignacion, AsignacionMovimiento.asignacion_id == Asignacion.id)
                .options(
                    joinedload(AsignacionMovimiento.producto),
                    joinedload(AsignacionMovimiento.asignacion).joinedload(Asignacion.empleado),
                )
                .filter(AsignacionMovimiento.fecha >= inicio_dt, AsignacionMovimiento.fecha < fin_dt)
            )
            if empleado_id is not None:
                movimientos_q = movimientos_q.filter(Asignacion.empleado_id == empleado_id)
            movimientos = movimientos_q.all()

            por_empleado: dict[int, dict] = {}
            for m in movimientos:
                emp = m.asignacion.empleado
                grupo = por_empleado.setdefault(
                    emp.id,
                    {"empleado_id": emp.id, "empleado": emp.nombre, "hora": m.fecha, "productos": set(), "unidades": 0, "valor": 0.0},
                )
                if m.fecha < grupo["hora"]:
                    grupo["hora"] = m.fecha
                grupo["productos"].add(m.producto_id)
                grupo["unidades"] += m.cantidad
                grupo["valor"] += m.cantidad * m.precio_unitario

            asignaciones_data = [
                {
                    "empleado_id": g["empleado_id"],
                    "empleado": g["empleado"],
                    "hora": g["hora"].strftime("%H:%M"),
                    "productos": len(g["productos"]),
                    "unidades": g["unidades"],
                    "valor": g["valor"],
                }
                for g in sorted(por_empleado.values(), key=lambda g: g["hora"])
            ]

            cierres_q = (
                session.query(Cierre)
                .join(Asignacion, Cierre.asignacion_id == Asignacion.id)
                .options(joinedload(Cierre.asignacion).joinedload(Asignacion.empleado))
                .filter(Cierre.fecha_hora >= inicio_dt, Cierre.fecha_hora < fin_dt)
                .order_by(Cierre.fecha_hora)
            )
            if empleado_id is not None:
                cierres_q = cierres_q.filter(Asignacion.empleado_id == empleado_id)
            cierres = cierres_q.all()

            cierres_data = []
            for c in cierres:
                cierres_data.append(
                    {
                        "hora": c.fecha_hora.strftime("%H:%M"),
                        "empleado": c.asignacion.empleado.nombre,
                        "efectivo_entregado": c.efectivo_entregado,
                        "transferencias": c.transferencias,
                        "total_recibido": c.efectivo_entregado + c.transferencias,
                    }
                )

            abonos_q = (
                session.query(EntregaDinero)
                .join(Asignacion, EntregaDinero.asignacion_id == Asignacion.id)
                .options(
                    joinedload(EntregaDinero.asignacion).joinedload(Asignacion.empleado),
                    joinedload(EntregaDinero.entrega),
                )
                .filter(EntregaDinero.fecha >= inicio_dt, EntregaDinero.fecha < fin_dt)
                .order_by(EntregaDinero.fecha)
            )
            if empleado_id is not None:
                abonos_q = abonos_q.filter(Asignacion.empleado_id == empleado_id)

            abonos_data = [
                {
                    "hora": a.fecha.strftime("%H:%M"),
                    "empleado": a.asignacion.empleado.nombre,
                    "factura": _rotulo_factura(a.entrega),
                    "monto": a.monto,
                    "observaciones": a.observaciones or "",
                }
                for a in abonos_q
            ]
            dinero_abonado = sum(a["monto"] for a in abonos_data)

            deudas_q = session.query(Deuda).filter(Deuda.fecha == fecha)
            if empleado_id is not None:
                deudas_q = deudas_q.filter(Deuda.empleado_id == empleado_id)
            deudas = deudas_q.all()
            # A proposito el monto original y no monto_pendiente: el calendario
            # cuenta lo que paso ese dia, y ese dia se fio esta cantidad. Que el
            # cliente abonara despues es un hecho de otra fecha.
            deuda_valor = sum(d.cantidad * d.precio_unitario for d in deudas)
            deuda_clientes = len({d.cliente_id for d in deudas})

            dinero_entregado = sum(a["valor"] for a in asignaciones_data)
            dinero_recibido = sum(c["total_recibido"] for c in cierres_data)

            # Mercancia flotante: para los vendedores con actividad este dia (o el vendedor filtrado),
            # su estado EN VIVO (no es un historico reconstruido, sino lo que tienen en mano ahora mismo).
            if empleado_id is not None:
                empleados_relevantes = {empleado_id}
            else:
                empleados_relevantes = set(por_empleado.keys())
                empleados_relevantes.update(c.asignacion.empleado_id for c in cierres)

            flotante_data = []
            if empleados_relevantes:
                asignaciones_actuales = (
                    session.query(Asignacion)
                    .options(
                        joinedload(Asignacion.empleado),
                        joinedload(Asignacion.detalles).joinedload(AsignacionDetalle.producto),
                    )
                    .filter(
                        Asignacion.empleado_id.in_(empleados_relevantes),
                        Asignacion.periodo == fecha.replace(day=1),
                    )
                    .all()
                )
                for a in asignaciones_actuales:
                    unidades = 0
                    valor = 0.0
                    for d in a.detalles:
                        restante = d.cantidad_disponible
                        if restante > 0:
                            unidades += restante
                            valor += restante * d.precio_unitario
                    if unidades > 0:
                        flotante_data.append({"empleado": a.empleado.nombre, "unidades": unidades, "valor": valor})

            return {
                "asignaciones": asignaciones_data,
                "cierres": cierres_data,
                "abonos": abonos_data,
                "dinero_abonado": dinero_abonado,
                "deuda": {"valor_total": deuda_valor, "clientes": deuda_clientes},
                "dinero_entregado": dinero_entregado,
                "dinero_recibido": dinero_recibido,
                "mercancia_flotante": flotante_data,
            }
