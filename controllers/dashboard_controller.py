from datetime import date, datetime, timedelta

from sqlalchemy import func
from sqlalchemy.orm import joinedload

from database.db import SessionLocal
from models.abono_cliente import AbonoCliente
from models.notificacion_stock import NotificacionStock
from models.producto import Producto
from models.deuda import Deuda, EstadoDeuda
from models.empleado import Empleado
from models.asignacion import Asignacion
from models.venta import Venta, VentaDetalle


def _rango_mes(hoy: date) -> tuple[date, date]:
    inicio = hoy.replace(day=1)
    fin = (
        inicio.replace(year=inicio.year + 1, month=1)
        if inicio.month == 12
        else inicio.replace(month=inicio.month + 1)
    )
    return inicio, fin


def _facturado(session, desde: date, hasta: date, empleado_id: int | None = None) -> dict:
    """Cuanto se vendio en un rango: el valor de la mercancia despachada, cobrada
    o fiada. Es distinto de la plata que entro, que va en _recaudado."""
    consulta = (
        session.query(
            func.count(func.distinct(Venta.id)),
            func.sum(VentaDetalle.cantidad * VentaDetalle.precio_unitario),
            func.sum(VentaDetalle.cantidad),
        )
        .join(VentaDetalle, VentaDetalle.venta_id == Venta.id)
        .filter(Venta.fecha >= desde, Venta.fecha < hasta)
    )
    if empleado_id is not None:
        consulta = consulta.filter(Venta.empleado_id == empleado_id)

    cantidad, monto, unidades = consulta.one()
    return {
        "cantidad": cantidad or 0,
        "monto": round(float(monto or 0), 2),
        "unidades": int(unidades or 0),
    }


def _recaudado(session, desde: date, hasta: date, empleado_id: int | None = None) -> float:
    """Plata que de verdad entro en el rango, por los dos caminos: lo que el
    cliente paga al comprar y lo que abona despues sobre un fiado.

    Antes esto sumaba el valor completo de las deudas marcadas como pagadas, que
    no es lo mismo: contaba de una toda la venta el dia en que se saldaba, y no
    contaba nada de lo que se cobra de contado."""
    consulta_ventas = session.query(
        func.sum(Venta.monto_efectivo + Venta.monto_electronico)
    ).filter(Venta.fecha >= desde, Venta.fecha < hasta)

    consulta_abonos = session.query(func.sum(AbonoCliente.monto)).filter(
        AbonoCliente.fecha >= desde, AbonoCliente.fecha < hasta
    )

    if empleado_id is not None:
        consulta_ventas = consulta_ventas.filter(Venta.empleado_id == empleado_id)
        consulta_abonos = consulta_abonos.filter(AbonoCliente.empleado_id == empleado_id)

    return round(float(consulta_ventas.scalar() or 0) + float(consulta_abonos.scalar() or 0), 2)


# Franja del dia en que la empresa trabaja. Fuera de ella la linea seria una
# fila de ceros que no dice nada y solo aplasta las horas que si tienen venta.
HORA_INICIO_JORNADA = 6
HORA_FIN_JORNADA = 20


def _ventas_por_hora_hoy(session, empleado_id: int | None = None) -> list[dict]:
    """Lo vendido hoy, hora por hora. Es la linea de la tarjeta de ventas de hoy."""
    hoy = date.today()
    inicio = datetime.combine(hoy, datetime.min.time())
    fin = inicio + timedelta(days=1)

    consulta = (
        session.query(
            Venta.fecha,
            func.sum(VentaDetalle.cantidad * VentaDetalle.precio_unitario),
        )
        .join(VentaDetalle, VentaDetalle.venta_id == Venta.id)
        .filter(Venta.fecha >= inicio, Venta.fecha < fin)
        .group_by(Venta.id)
    )
    if empleado_id is not None:
        consulta = consulta.filter(Venta.empleado_id == empleado_id)

    por_hora: dict[int, float] = {}
    for fecha, total in consulta.all():
        por_hora[fecha.hour] = por_hora.get(fecha.hour, 0.0) + float(total or 0)

    # Lo vendido antes de abrir o despues de cerrar no se pierde: se recuesta
    # contra la primera o la ultima hora de la franja, que es donde el ojo lo
    # va a buscar.
    for hora, monto in list(por_hora.items()):
        if hora < HORA_INICIO_JORNADA:
            por_hora[HORA_INICIO_JORNADA] = por_hora.get(HORA_INICIO_JORNADA, 0.0) + monto
            del por_hora[hora]
        elif hora > HORA_FIN_JORNADA:
            por_hora[HORA_FIN_JORNADA] = por_hora.get(HORA_FIN_JORNADA, 0.0) + monto
            del por_hora[hora]

    return [
        {"etiqueta": f"{h}:00", "monto": round(por_hora.get(h, 0.0), 2)}
        for h in range(HORA_INICIO_JORNADA, HORA_FIN_JORNADA + 1)
    ]


def _ventas_por_dia_mes(session, empleado_id: int | None = None) -> list[dict]:
    """Lo vendido cada dia del mes hasta hoy. Son las barras de la tarjeta del mes.

    Solo hasta hoy: pintar el resto del mes como barras en cero haria parecer
    que las ventas se derrumbaron, cuando esos dias todavia no han pasado.
    """
    hoy = date.today()
    inicio_mes, _ = _rango_mes(hoy)
    inicio = datetime.combine(inicio_mes, datetime.min.time())
    fin = datetime.combine(hoy + timedelta(days=1), datetime.min.time())

    consulta = (
        session.query(
            Venta.fecha,
            func.sum(VentaDetalle.cantidad * VentaDetalle.precio_unitario),
        )
        .join(VentaDetalle, VentaDetalle.venta_id == Venta.id)
        .filter(Venta.fecha >= inicio, Venta.fecha < fin)
        .group_by(Venta.id)
    )
    if empleado_id is not None:
        consulta = consulta.filter(Venta.empleado_id == empleado_id)

    por_dia: dict[int, float] = {}
    for fecha, total in consulta.all():
        dia = fecha.day if hasattr(fecha, "day") else fecha
        por_dia[dia] = por_dia.get(dia, 0.0) + float(total or 0)

    return [
        {"etiqueta": str(d), "monto": round(por_dia.get(d, 0.0), 2)}
        for d in range(1, hoy.day + 1)
    ]


class DashboardController:
    def resumen(self) -> dict:
        with SessionLocal() as session:
            hoy = date.today()
            manana = hoy + timedelta(days=1)
            inicio_mes, fin_mes = _rango_mes(hoy)

            inventario_total = sum(
                p.precio * p.stock for p in session.query(Producto).all()
            )

            pendientes = (
                session.query(Deuda).filter(Deuda.estado == EstadoDeuda.PENDIENTE).all()
            )
            # Solo lo que falta por cobrar: una deuda a la que el cliente ya le
            # abonó no puede seguir contando por su monto original.
            deudas_total = sum(d.monto_pendiente for d in pendientes)
            deudas_clientes = len(
                {d.cliente_id for d in pendientes if d.monto_pendiente > 0.01}
            )

            return {
                "ventas_hoy": _facturado(session, hoy, manana),
                "ventas_mes": _facturado(session, inicio_mes, fin_mes),
                "dinero_recaudado_mes": _recaudado(session, inicio_mes, fin_mes),
                "deudas_pendientes": {
                    "monto": round(deudas_total, 2),
                    "clientes": deudas_clientes,
                },
                "inventario_total": inventario_total,
                # Las minigraficas de las dos tarjetas de ventas.
                "chispa_hoy": _ventas_por_hora_hoy(session),
                "chispa_mes": _ventas_por_dia_mes(session),
            }

    def productos_bajo_stock(self) -> list[dict]:
        """Alertas de stock bajo, con su estado de leida/silenciada.

        Una alerta silenciada no se devuelve, salvo que el stock haya bajado por
        debajo del que tenia al silenciarla: el usuario dejo de querer verla
        sabiendo como estaba, no aceptando que empeorara. Lo mismo para "leida":
        vuelve a contar como nueva si el producto sigue cayendo.
        """
        with SessionLocal() as session:
            productos = (
                session.query(Producto)
                .filter(Producto.stock < Producto.stock_minimo)
                .order_by(Producto.stock)
                .all()
            )
            estados = {
                n.producto_id: n
                for n in session.query(NotificacionStock)
                .filter(NotificacionStock.producto_id.in_([p.id for p in productos] or [0]))
                .all()
            }

            alertas = []
            for p in productos:
                estado = estados.get(p.id)
                silenciado = estado.stock_al_silenciar if estado else None
                if silenciado is not None and p.stock >= silenciado:
                    continue

                leido = estado.stock_al_leer if estado else None
                alertas.append(
                    {
                        "producto_id": p.id,
                        "nombre": p.nombre,
                        "stock_actual": p.stock,
                        "mensaje": f"{p.nombre} está próximo a agotarse",
                        "leida": leido is not None and p.stock >= leido,
                    }
                )
            return alertas

    @staticmethod
    def _marcar(session, producto_id: int, campo: str, stock: int) -> None:
        estado = session.get(NotificacionStock, producto_id)
        if estado is None:
            estado = NotificacionStock(producto_id=producto_id)
            session.add(estado)
        setattr(estado, campo, stock)
        estado.actualizada = datetime.now()

    def marcar_notificaciones_leidas(self) -> dict:
        """Apaga el contador: las alertas siguen visibles, pero ya no son nuevas."""
        with SessionLocal() as session:
            productos = (
                session.query(Producto).filter(Producto.stock < Producto.stock_minimo).all()
            )
            for p in productos:
                self._marcar(session, p.id, "stock_al_leer", p.stock)
            session.commit()
            return {"ok": True, "marcadas": len(productos)}

    def silenciar_notificaciones(self) -> dict:
        """Quita las alertas de la lista. Vuelven solo si el stock baja aun mas."""
        with SessionLocal() as session:
            productos = (
                session.query(Producto).filter(Producto.stock < Producto.stock_minimo).all()
            )
            silenciadas = 0
            for p in productos:
                estado = session.get(NotificacionStock, p.id)
                # Las ya silenciadas y sin empeorar ni siquiera se estan viendo.
                if estado is not None and estado.stock_al_silenciar is not None and p.stock >= estado.stock_al_silenciar:
                    continue
                self._marcar(session, p.id, "stock_al_silenciar", p.stock)
                self._marcar(session, p.id, "stock_al_leer", p.stock)
                silenciadas += 1
            session.commit()
            return {"ok": True, "silenciadas": silenciadas}

    def ultimas_asignaciones(self, limite: int = 6) -> list[dict]:
        with SessionLocal() as session:
            asignaciones = (
                session.query(Asignacion)
                .options(joinedload(Asignacion.detalles), joinedload(Asignacion.empleado))
                .order_by(Asignacion.id.desc())
                .limit(limite)
                .all()
            )
            return [
                {
                    "fecha": a.periodo.strftime("%d/%m/%Y"),
                    "vendedor": a.empleado.nombre,
                    "productos": len(a.detalles),
                    # Es un registro de entregas: vale lo que se entregó ese día,
                    # aunque después el vendedor haya devuelto parte.
                    "valor_total": sum(
                        d.cantidad_recibida * d.precio_unitario for d in a.detalles
                    ),
                }
                for a in asignaciones
            ]

    def deudas_por_cobrar(self, limite: int = 6, empleado_id: int | None = None) -> list[dict]:
        """Los clientes que más deben, uno por fila.

        Antes se listaban las líneas sueltas de Deuda, que son fragmentos por
        producto: un cliente aparecía varias veces y ninguna de esas filas era
        lo que realmente debía."""
        with SessionLocal() as session:
            consulta = (
                session.query(Deuda)
                .options(joinedload(Deuda.cliente))
                .filter(Deuda.estado == EstadoDeuda.PENDIENTE)
            )
            # Las deudas de un vendedor son las que nacieron de sus ventas: el
            # riesgo de fiar lo corre quien fio.
            if empleado_id is not None:
                consulta = consulta.filter(Deuda.empleado_id == empleado_id)
            deudas = consulta.all()

            consulta_abonos = session.query(
                AbonoCliente.cliente_id, func.max(AbonoCliente.fecha)
            ).group_by(AbonoCliente.cliente_id)
            if empleado_id is not None:
                consulta_abonos = consulta_abonos.filter(AbonoCliente.empleado_id == empleado_id)

            ultimo_abono: dict[int, date] = {}
            for cliente_id, fecha in consulta_abonos.all():
                ultimo_abono[cliente_id] = fecha

            hoy = date.today()
            por_cliente: dict[int, dict] = {}
            for d in deudas:
                pendiente = d.monto_pendiente
                if pendiente <= 0.01:
                    continue
                info = por_cliente.setdefault(
                    d.cliente_id,
                    {"cliente": d.cliente.nombre, "monto": 0.0, "desde": d.fecha},
                )
                info["monto"] += pendiente
                info["desde"] = min(info["desde"], d.fecha)

            filas = [
                {
                    "cliente": info["cliente"],
                    "monto": round(info["monto"], 2),
                    "ultimo_abono": (
                        ultimo_abono[cliente_id].strftime("%d/%m/%Y")
                        if cliente_id in ultimo_abono
                        else "-"
                    ),
                    "dias": (hoy - info["desde"]).days,
                }
                for cliente_id, info in por_cliente.items()
            ]
            filas.sort(key=lambda f: f["monto"], reverse=True)
            return filas[:limite]

    def ventas_ultimos_dias(self, dias: int = 7, empleado_id: int | None = None) -> list[dict]:
        """Facturado por día, incluyendo los días sin ventas.

        Los días vacíos van igual: un hueco en la barra dice tanto como una barra
        alta, y saltárselos deformaría la comparación entre días."""
        with SessionLocal() as session:
            hoy = date.today()
            desde = hoy - timedelta(days=dias - 1)

            consulta = (
                session.query(
                    Venta.fecha,
                    func.sum(VentaDetalle.cantidad * VentaDetalle.precio_unitario),
                )
                .join(VentaDetalle, VentaDetalle.venta_id == Venta.id)
                .filter(Venta.fecha >= desde, Venta.fecha < hoy + timedelta(days=1))
                .group_by(Venta.id)
            )
            if empleado_id is not None:
                consulta = consulta.filter(Venta.empleado_id == empleado_id)

            por_dia: dict[date, float] = {}
            for venta, total in consulta.all():
                dia = venta.date() if hasattr(venta, "date") else venta
                por_dia[dia] = por_dia.get(dia, 0.0) + float(total or 0)

            dias_es = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
            return [
                {
                    "fecha": (dia := desde + timedelta(days=i)).isoformat(),
                    "etiqueta": dias_es[dia.weekday()],
                    "dia_mes": dia.day,
                    "monto": round(por_dia.get(dia, 0.0), 2),
                }
                for i in range(dias)
            ]

    def productos_mas_vendidos(self, limite: int = 5, empleado_id: int | None = None) -> list[dict]:
        """Qué se está moviendo este mes, en unidades y en plata."""
        with SessionLocal() as session:
            inicio_mes, fin_mes = _rango_mes(date.today())

            consulta = (
                session.query(
                    Producto.nombre,
                    func.sum(VentaDetalle.cantidad),
                    func.sum(VentaDetalle.cantidad * VentaDetalle.precio_unitario),
                )
                .join(VentaDetalle, VentaDetalle.producto_id == Producto.id)
                .join(Venta, Venta.id == VentaDetalle.venta_id)
                .filter(Venta.fecha >= inicio_mes, Venta.fecha < fin_mes)
            )
            if empleado_id is not None:
                consulta = consulta.filter(Venta.empleado_id == empleado_id)
            filas = (
                consulta.group_by(Producto.id)
                .order_by(func.sum(VentaDetalle.cantidad * VentaDetalle.precio_unitario).desc())
                .limit(limite)
                .all()
            )
            return [
                {"nombre": nombre, "unidades": int(unidades or 0), "monto": round(float(monto or 0), 2)}
                for nombre, unidades, monto in filas
            ]

    def actividad_vendedores(self) -> list[dict]:
        with SessionLocal() as session:
            inicio_mes, fin_mes = _rango_mes(date.today())

            resultado = []
            for v in session.query(Empleado).filter(Empleado.activo.is_(True)).all():
                facturado = _facturado(session, inicio_mes, fin_mes, v.id)
                resultado.append(
                    {
                        "vendedor": v.nombre,
                        "ventas": facturado["monto"],
                        "recaudado": _recaudado(session, inicio_mes, fin_mes, v.id),
                        # La columna se titula "Productos": son unidades vendidas,
                        # no el número de renglones de su mercancía asignada.
                        "recibos": facturado["unidades"],
                    }
                )
            resultado.sort(key=lambda r: r["ventas"], reverse=True)
            return resultado

    def resumen_vendedor(self, empleado_id: int) -> dict:
        """Las mismas cifras del dashboard, pero de un vendedor.

        No reutiliza resumen() con un filtro porque las tarjetas no son las
        mismas: el inventario de la empresa no es suyo, y en cambio si lo es
        cuanta de la plata que recogio ya entrego.
        """
        from models.entrega_dinero import EntregaDinero
        from models.asignacion import Asignacion

        with SessionLocal() as session:
            hoy = date.today()
            inicio_mes, fin_mes = _rango_mes(hoy)

            abonado_mes = (
                session.query(func.sum(EntregaDinero.monto))
                .join(Asignacion, Asignacion.id == EntregaDinero.asignacion_id)
                .filter(
                    Asignacion.empleado_id == empleado_id,
                    EntregaDinero.fecha >= inicio_mes,
                    EntregaDinero.fecha < fin_mes,
                )
                .scalar()
            )

            pendientes = (
                session.query(Deuda)
                .filter(
                    Deuda.estado == EstadoDeuda.PENDIENTE,
                    Deuda.empleado_id == empleado_id,
                )
                .all()
            )
            deudas_total = sum(d.monto_pendiente for d in pendientes)
            deudas_clientes = len(
                {d.cliente_id for d in pendientes if d.monto_pendiente > 0.01}
            )

            return {
                "ok": True,
                "ventas_mes": _facturado(session, inicio_mes, fin_mes, empleado_id),
                "chispa_mes": _ventas_por_dia_mes(session, empleado_id),
                "recaudado_mes": _recaudado(session, inicio_mes, fin_mes, empleado_id),
                "abonado_mes": round(float(abonado_mes or 0), 2),
                "deudas_pendientes": {
                    "monto": round(deudas_total, 2),
                    "clientes": deudas_clientes,
                },
                "ventas_7d": self.ventas_ultimos_dias(7, empleado_id),
                "mas_vendidos": self.productos_mas_vendidos(5, empleado_id),
                "deudas_por_cobrar": self.deudas_por_cobrar(6, empleado_id),
            }
