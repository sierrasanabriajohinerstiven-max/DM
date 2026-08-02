import calendar
from datetime import date, datetime, timedelta

from sqlalchemy.orm import joinedload

from database.db import SessionLocal
from models.asignacion import Asignacion
from models.asignacion_detalle import AsignacionDetalle
from models.venta import Venta, VentaDetalle
from models.cierre import Cierre
from models.deuda import Deuda


class CalendarioController:
    def resumen_mes(self, anio: int, mes: int, empleado_id: int | None = None) -> dict:
        """Por dia del mes: cuantas asignaciones, recibos y cierres hubo (para pintar los puntos).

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
            dia = resumen.setdefault(llave, {"asignaciones": 0, "recibos": 0, "cierres": 0})
            dia[clave] += 1

        with SessionLocal() as session:
            asignaciones_q = session.query(Asignacion).filter(
                Asignacion.fecha_creacion >= inicio_dt, Asignacion.fecha_creacion < fin_dt
            )
            ventas_q = session.query(Venta).filter(Venta.fecha >= inicio_dt, Venta.fecha < fin_dt)
            cierres_q = (
                session.query(Cierre)
                .join(Asignacion, Cierre.asignacion_id == Asignacion.id)
                .filter(Cierre.fecha_hora >= inicio_dt, Cierre.fecha_hora < fin_dt)
            )

            if empleado_id is not None:
                asignaciones_q = asignaciones_q.filter(Asignacion.empleado_id == empleado_id)
                ventas_q = ventas_q.filter(Venta.empleado_id == empleado_id)
                cierres_q = cierres_q.filter(Asignacion.empleado_id == empleado_id)

            for a in asignaciones_q:
                marcar(a.fecha_creacion.date(), "asignaciones")

            for v in ventas_q:
                marcar(v.fecha.date(), "recibos")

            for c in cierres_q:
                marcar(c.fecha_hora.date(), "cierres")

        return resumen

    def detalle_dia(self, fecha_iso: str, empleado_id: int | None = None) -> dict:
        """Movimientos de un dia. Si se pasa empleado_id, solo los de ese vendedor."""
        fecha = date.fromisoformat(fecha_iso)
        inicio_dt = datetime.combine(fecha, datetime.min.time())
        fin_dt = inicio_dt + timedelta(days=1)

        with SessionLocal() as session:
            asignaciones_q = (
                session.query(Asignacion)
                .options(
                    joinedload(Asignacion.empleado),
                    joinedload(Asignacion.detalles).joinedload(AsignacionDetalle.producto),
                )
                .filter(Asignacion.fecha_creacion >= inicio_dt, Asignacion.fecha_creacion < fin_dt)
            )
            if empleado_id is not None:
                asignaciones_q = asignaciones_q.filter(Asignacion.empleado_id == empleado_id)
            asignaciones = asignaciones_q.all()

            asignaciones_data = []
            for a in asignaciones:
                detalles = [d for d in a.detalles if d.cantidad_nueva > 0]
                asignaciones_data.append(
                    {
                        "empleado": a.empleado.nombre,
                        "hora": a.fecha_creacion.strftime("%H:%M"),
                        "productos": len(detalles),
                        "unidades": sum(d.cantidad_nueva for d in detalles),
                        "valor": sum(d.cantidad_nueva * d.producto.precio for d in detalles),
                    }
                )

            ventas_q = (
                session.query(Venta)
                .options(
                    joinedload(Venta.empleado),
                    joinedload(Venta.cliente),
                    joinedload(Venta.detalles).joinedload(VentaDetalle.producto),
                )
                .filter(Venta.fecha >= inicio_dt, Venta.fecha < fin_dt)
                .order_by(Venta.fecha)
            )
            if empleado_id is not None:
                ventas_q = ventas_q.filter(Venta.empleado_id == empleado_id)
            ventas = ventas_q.all()

            recibos_data = []
            empleados_con_venta = set()
            for v in ventas:
                subtotal = sum(d.cantidad * d.precio_unitario for d in v.detalles)
                empleados_con_venta.add(v.empleado_id)
                recibos_data.append(
                    {
                        "hora": v.fecha.strftime("%H:%M"),
                        "empleado": v.empleado.nombre,
                        "cliente": v.cliente.nombre,
                        "tipo_pago": v.tipo_pago.value,
                        "total": subtotal,
                        "productos": [{"nombre": d.producto.nombre, "cantidad": d.cantidad} for d in v.detalles],
                    }
                )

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

            deudas_q = session.query(Deuda).filter(Deuda.fecha == fecha)
            if empleado_id is not None:
                deudas_q = deudas_q.filter(Deuda.empleado_id == empleado_id)
            deudas = deudas_q.all()
            deuda_valor = sum(d.cantidad * d.precio_unitario for d in deudas)
            deuda_clientes = len({d.cliente_id for d in deudas})

            dinero_entregado = sum(a["valor"] for a in asignaciones_data)
            dinero_recibido = sum(c["total_recibido"] for c in cierres_data)

            # Mercancia flotante: para los vendedores con actividad este dia (o el vendedor filtrado),
            # su estado EN VIVO (no es un historico reconstruido, sino lo que tienen en mano ahora mismo).
            if empleado_id is not None:
                empleados_relevantes = {empleado_id}
            else:
                empleados_relevantes = set(empleados_con_venta)
                empleados_relevantes.update(a.empleado_id for a in asignaciones)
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
                        restante = d.cantidad_nueva + d.cantidad_trasladada - d.cantidad_vendida - d.cantidad_sobrante
                        if restante > 0:
                            unidades += restante
                            valor += restante * d.producto.precio
                    if unidades > 0:
                        flotante_data.append({"empleado": a.empleado.nombre, "unidades": unidades, "valor": valor})

            return {
                "asignaciones": asignaciones_data,
                "recibos": recibos_data,
                "cierres": cierres_data,
                "deuda": {"valor_total": deuda_valor, "clientes": deuda_clientes},
                "dinero_entregado": dinero_entregado,
                "dinero_recibido": dinero_recibido,
                "mercancia_flotante": flotante_data,
            }
