from datetime import date, datetime

from sqlalchemy.orm import joinedload

from config import EMPRESA
from database.db import SessionLocal
from models.asignacion import Asignacion, EstadoAsignacion
from models.asignacion_detalle import AsignacionDetalle
from models.asignacion_movimiento import AsignacionMovimiento
from models.empleado import Empleado
from models.entrega_dinero import EntregaDinero
from models.entrega_mercancia import EntregaMercancia
from models.producto import Producto
from models.historial import TipoAccionHistorial
from controllers.historial_controller import HistorialController
from controllers.cartera_controller import cuentas_asignacion
from controllers.configuracion_controller import (
    dias_anticipo_nuevo_ciclo,
    permitir_varios_ciclos_mes,
)
from controllers.inventario_controller import registrar_movimiento
from models.movimiento_inventario import TipoMovimiento
from utils.ciclos import (
    asignacion_vigente,
    dias_hasta_fin_de_mes,
    periodo_de,
    periodo_siguiente,
    periodos_vigentes,
)
from utils.festivos_colombia import ultimo_dia_habil_mes


def _periodo_actual() -> date:
    return date.today().replace(day=1)


def obtener_fecha_limite_mes_actual() -> str:
    periodo = _periodo_actual()
    return ultimo_dia_habil_mes(periodo.year, periodo.month).isoformat()


def _cantidad_total(d: AsignacionDetalle) -> int:
    """Lo que el vendedor tiene a su cargo: lo recibido menos lo que ya devolvio.

    Es la medida que manda en las pantallas de mercancia y en su deuda. Lo vendido
    sigue contando, porque vender no salda nada: cambia producto por plata que
    todavia tiene que entregar."""
    return d.cantidad_a_cargo


def _formato_moneda(valor: float) -> str:
    return f"${valor:,.0f}".replace(",", ".")


class AsignacionController:
    def __init__(self):
        self.historial = HistorialController()

    def resumen_por_empleado(self) -> dict[int, dict]:
        """Totales de mercancia de la asignacion ABIERTA de cada empleado (para las tarjetas).

        Una vez que un vendedor cierra ruta, su asignacion pasa a CERRADA y deja de aparecer
        aqui: la tarjeta vuelve a ofrecer "Asignar mercancia" en vez de "Ver detalles"."""
        with SessionLocal() as session:
            asignaciones = (
                session.query(Asignacion)
                .options(joinedload(Asignacion.detalles).joinedload(AsignacionDetalle.producto))
                .filter(Asignacion.estado == EstadoAsignacion.ABIERTA)
                .all()
            )
            resumen = {}
            for a in asignaciones:
                detalles = [d for d in a.detalles if _cantidad_total(d) > 0]
                if not detalles:
                    continue
                resumen[a.empleado_id] = {
                    "productos": len(detalles),
                    "total_unidades": sum(_cantidad_total(d) for d in detalles),
                    "total_valor": sum(_cantidad_total(d) * d.precio_unitario for d in detalles),
                    "fecha_limite": a.fecha_limite.isoformat() if a.fecha_limite else None,
                }
            return resumen

    def mercancias_activas(self) -> list[dict]:
        """Vendedores que tienen mercancia en la calle ahora mismo.

        Es la lista desde la que se registra una venta: lo unico que hace falta
        saber para elegir contra quien se carga es quien tiene producto y cuanto
        le queda sin vender."""
        with SessionLocal() as session:
            asignaciones = (
                session.query(Asignacion)
                .options(
                    joinedload(Asignacion.detalles).joinedload(AsignacionDetalle.producto),
                    joinedload(Asignacion.empleado),
                )
                .filter(Asignacion.estado == EstadoAsignacion.ABIERTA)
                .order_by(Asignacion.id.desc())
                .all()
            )

            resultado = []
            for a in asignaciones:
                con_carga = [d for d in a.detalles if d.cantidad_a_cargo > 0]
                if not con_carga:
                    continue
                disponibles = [d for d in con_carga if d.cantidad_disponible > 0]
                resultado.append(
                    {
                        "asignacion_id": a.id,
                        "empleado_id": a.empleado_id,
                        "vendedor": a.empleado.nombre,
                        "telefono": a.empleado.telefono,
                        "recibo": f"{a.consecutivo:04d}" if a.consecutivo else "—",
                        "productos": len(disponibles),
                        "unidades": sum(d.cantidad_disponible for d in disponibles),
                        "valor": round(
                            sum(d.cantidad_disponible * d.precio_unitario for d in disponibles), 2
                        ),
                        "fecha_limite": a.fecha_limite.isoformat() if a.fecha_limite else None,
                        # Sin nada que vender la fila sigue visible, pero avisa: el
                        # vendedor tiene mercancia a cargo y ya la despachó toda.
                        "puede_vender": len(disponibles) > 0,
                    }
                )
            resultado.sort(key=lambda m: m["vendedor"])
            return resultado

    def obtener_asignacion(self, empleado_id: int) -> dict:
        with SessionLocal() as session:
            asignacion = asignacion_vigente(
                session.query(Asignacion)
                .options(
                    joinedload(Asignacion.detalles).joinedload(AsignacionDetalle.producto),
                    joinedload(Asignacion.entregas),
                )
                .filter(Asignacion.empleado_id == empleado_id, Asignacion.periodo.in_(periodos_vigentes()))
            )
            if asignacion is None:
                return {
                    "asignacion_id": None,
                    "fecha_limite": None,
                    "cerrada": False,
                    "detalles": [],
                    "entregas": [],
                    "valor_bruto": 0.0,
                    "total_entregado": 0.0,
                    "saldo": 0.0,
                }

            # Los tres numeros salen de la misma funcion que usan Cartera y Cierre.
            # Calculados aparte, esta pantalla mostraba un saldo distinto del de Cartera
            # apenas se resolvia un sobrante: alli ya habia abonado y aqui no.
            cuentas = cuentas_asignacion(asignacion)
            valor_bruto = round(cuentas["recibido"] - cuentas["devuelto"], 2)
            total_entregado = cuentas["abonado"]

            return {
                "asignacion_id": asignacion.id,
                "fecha_limite": asignacion.fecha_limite.isoformat() if asignacion.fecha_limite else None,
                "cerrada": asignacion.estado == EstadoAsignacion.CERRADA,
                "detalles": [
                    {
                        "detalle_id": d.id,
                        "producto_id": d.producto_id,
                        "nombre": d.producto.nombre,
                        "precio": d.precio_unitario,
                        "cantidad": _cantidad_total(d),
                        "devuelta": d.cantidad_devuelta,
                        # Tope de lo que se puede devolver: lo vendido ya no esta en la mano.
                        "disponible": d.cantidad_disponible,
                    }
                    for d in asignacion.detalles
                    if _cantidad_total(d) > 0
                ],
                "entregas": [
                    {
                        "id": e.id,
                        "fecha": e.fecha.strftime("%d/%m/%Y %H:%M"),
                        "monto": e.monto,
                        "observaciones": e.observaciones or "",
                    }
                    for e in sorted(asignacion.entregas, key=lambda e: e.fecha, reverse=True)
                ],
                "valor_bruto": valor_bruto,
                "total_entregado": total_entregado,
                "saldo": cuentas["saldo"],
            }

    @staticmethod
    def _sumar_mercancia(detalle: AsignacionDetalle, cantidad: int, precio: float, trasladada: bool = False):
        """Suma mercancia al detalle y recalcula su precio como promedio ponderado.

        Sin esto, entregarle mas producto a un precio distinto revaluaria el que el
        vendedor ya tenia en la mano y le moveria una deuda que ya estaba contraida.

        El promedio se pondera sobre lo que tiene a cargo, no sobre lo recibido: si
        devolvio unidades, esas ya salieron de su deuda y no pueden seguir pesando
        en el precio de las que quedan."""
        cantidad_previa = _cantidad_total(detalle)
        valor_previo = cantidad_previa * (detalle.precio_unitario or 0.0)
        total = cantidad_previa + cantidad

        detalle.precio_unitario = ((valor_previo + cantidad * precio) / total) if total else precio
        if trasladada:
            detalle.cantidad_trasladada += cantidad
        else:
            detalle.cantidad_nueva += cantidad

    def registrar_entrega(self, empleado_id: int, monto: float, observaciones: str | None) -> dict:
        monto = float(monto)
        if monto <= 0:
            return {"ok": False, "error": "El monto debe ser mayor a cero."}

        with SessionLocal() as session:
            asignacion = self._obtener_o_crear_asignacion(session, empleado_id)
            if asignacion.estado == EstadoAsignacion.CERRADA:
                return {"ok": False, "error": "El mes de este vendedor ya fue cerrado."}

            session.add(
                EntregaDinero(
                    asignacion_id=asignacion.id,
                    fecha=datetime.now(),
                    monto=monto,
                    observaciones=(observaciones or "").strip() or None,
                )
            )
            nombre_empleado = session.get(Empleado, empleado_id).nombre
            session.commit()

        self.historial.registrar(
            TipoAccionHistorial.ENTREGA_DINERO,
            f"{nombre_empleado} le entregó {_formato_moneda(monto)} a la empresa",
            nombre_empleado,
        )
        return {"ok": True}

    def _obtener_o_crear_asignacion(self, session, empleado_id: int) -> Asignacion:
        """El ciclo de mercancia vigente del vendedor, o uno nuevo.

        Normalmente hay un solo ciclo por mes. Si el del mes ya se cerro, hay dos
        caminos, y el primero manda sobre el segundo:

        - Estamos en los ultimos dias del mes (ventana de anticipo): la mercancia
          que se entregue ya es la ruta del mes que viene, asi que el ciclo nuevo
          nace con el periodo del mes siguiente. Existe porque el ultimo dia del
          mes puede caer en fin de semana o festivo y la ruta se cierra antes: sin
          esto habria que esperar al dia 1 para volver a entregar.
        - Ajuste "permitir varios ciclos por mes" encendido: se abre otro ciclo
          del mismo mes. Con el apagado se devuelve el ciclo cerrado tal cual y
          quien llame responde el error de que el mes ya esta cerrado.
        """
        hoy = date.today()
        periodo = periodo_de(hoy)
        asignacion = asignacion_vigente(
            session.query(Asignacion).filter(
                Asignacion.empleado_id == empleado_id,
                Asignacion.periodo.in_(periodos_vigentes(hoy)),
            )
        )

        if asignacion is not None and asignacion.estado == EstadoAsignacion.CERRADA:
            anticipo = dias_anticipo_nuevo_ciclo(session)
            # La condicion del periodo evita saltar dos meses de golpe: si el
            # ciclo cerrado ya era el del mes siguiente, la ventana no vuelve a
            # aplicar.
            if asignacion.periodo == periodo and dias_hasta_fin_de_mes(hoy) <= anticipo:
                periodo = periodo_siguiente(periodo)
                asignacion = None
            elif permitir_varios_ciclos_mes(session):
                asignacion = None

        if asignacion is None:
            asignacion = Asignacion(
                empleado_id=empleado_id,
                periodo=periodo,
                fecha_creacion=datetime.now(),
                # Siempre el ultimo dia habil del mes al que pertenece el ciclo,
                # que con el anticipo puede no ser el mes en curso.
                fecha_limite=ultimo_dia_habil_mes(periodo.year, periodo.month),
            )
            session.add(asignacion)
            session.flush()
        return asignacion

    def guardar_lista(self, empleado_id: int, items: list[dict]) -> dict:
        """Agrega productos a la asignacion mensual del vendedor (se puede llamar varias veces
        al mes: cada llamada suma a lo que ya tenia, no reemplaza ni crea una asignacion nueva)."""
        if not items:
            return {"ok": False, "error": "La lista está vacía."}

        cantidades_por_producto: dict[int, int] = {}
        # Precio con el que se entrega ESTA vez. Puede no ser el del inventario:
        # la pantalla deja ajustarlo para una entrega concreta. Se queda en el
        # detalle de esta asignacion, no toca al producto ni a otros vendedores.
        precios_por_producto: dict[int, float] = {}
        for item in items:
            cantidad = int(item["cantidad"])
            if cantidad <= 0:
                return {"ok": False, "error": "Hay cantidades inválidas en la lista."}
            producto_id = int(item["producto_id"])
            cantidades_por_producto[producto_id] = cantidades_por_producto.get(producto_id, 0) + cantidad

            if item.get("precio_unitario") is not None:
                try:
                    precio = float(item["precio_unitario"])
                except (TypeError, ValueError):
                    return {"ok": False, "error": "Hay precios inválidos en la lista."}
                if precio < 0:
                    return {"ok": False, "error": "El precio no puede ser negativo."}
                # Si el mismo producto llega repetido, manda el ultimo precio dado.
                precios_por_producto[producto_id] = precio

        with SessionLocal() as session:
            productos = {
                pid: session.get(Producto, pid) for pid in cantidades_por_producto
            }
            for producto_id, cantidad in cantidades_por_producto.items():
                producto = productos[producto_id]
                if producto is None:
                    return {"ok": False, "error": "Uno de los productos ya no existe."}
                if cantidad > producto.stock:
                    return {
                        "ok": False,
                        "error": f"Stock insuficiente para {producto.nombre}. Disponible: {producto.stock}.",
                    }

            asignacion = self._obtener_o_crear_asignacion(session, empleado_id)
            if asignacion.estado == EstadoAsignacion.CERRADA:
                return {"ok": False, "error": "El mes de este vendedor ya fue cerrado."}

            ahora = datetime.now()
            # Todo lo que sale en esta llamada es una entrega, y una entrega es un
            # recibo. El numero no se pide aqui: se asigna al emitirlo, para no
            # gastar consecutivos en entregas que nadie llego a imprimir.
            entrega = EntregaMercancia(asignacion_id=asignacion.id, fecha=ahora)
            session.add(entrega)
            session.flush()

            for producto_id, cantidad in cantidades_por_producto.items():
                producto = productos[producto_id]
                detalle = (
                    session.query(AsignacionDetalle)
                    .filter(
                        AsignacionDetalle.asignacion_id == asignacion.id,
                        AsignacionDetalle.producto_id == producto_id,
                    )
                    .first()
                )
                if detalle is None:
                    detalle = AsignacionDetalle(
                        asignacion_id=asignacion.id,
                        producto_id=producto_id,
                        cantidad_trasladada=0,
                        cantidad_nueva=0,
                        cantidad_vendida=0,
                        cantidad_sobrante=0,
                    )
                    session.add(detalle)

                # Sin precio propio se usa el del inventario, como siempre.
                precio = precios_por_producto.get(producto_id, producto.precio)

                registrar_movimiento(
                    session, producto, TipoMovimiento.SALIDA_ASIGNACION, -cantidad,
                    f"Entrega a {session.get(Empleado, empleado_id).nombre}",
                    asignacion_id=asignacion.id,
                )
                self._sumar_mercancia(detalle, cantidad, precio)
                session.add(
                    AsignacionMovimiento(
                        asignacion_id=asignacion.id,
                        producto_id=producto_id,
                        entrega_id=entrega.id,
                        fecha=ahora,
                        cantidad=cantidad,
                        precio_unitario=precio,
                    )
                )

            nombre_empleado = session.get(Empleado, empleado_id).nombre
            total_unidades = sum(cantidades_por_producto.values())
            total_valor = sum(
                precios_por_producto.get(pid, productos[pid].precio) * cant
                for pid, cant in cantidades_por_producto.items()
            )

            session.commit()
            entrega_id = entrega.id

        self.historial.registrar(
            TipoAccionHistorial.ASIGNACION,
            f"Se asignó mercancía a {nombre_empleado} "
            f"({len(cantidades_por_producto)} producto(s), {total_unidades} unidades, {_formato_moneda(total_valor)})",
            nombre_empleado,
        )
        # La entrega vuelve para poder imprimir su recibo apenas se guarda.
        return {"ok": True, "entrega_id": entrega_id}

    def registrar_devolucion(self, detalle_id: int, cantidad: int, motivo: str | None = None) -> dict:
        """El vendedor trae mercancia de vuelta sin esperar al cierre del mes.

        Vuelve al inventario de inmediato y deja de pesar en su deuda. Solo se
        permite sobre un ciclo abierto: en uno cerrado la mercancia que quedo ya
        esta contabilizada como sobrante, y ese camino tiene su propio flujo
        (ver resolver_sobrantes). Habilitar los dos a la vez la devolveria dos veces."""
        try:
            cantidad = int(cantidad)
        except (TypeError, ValueError):
            return {"ok": False, "error": "La cantidad no es válida."}
        if cantidad <= 0:
            return {"ok": False, "error": "La cantidad debe ser mayor a cero."}

        with SessionLocal() as session:
            detalle = (
                session.query(AsignacionDetalle)
                .options(
                    joinedload(AsignacionDetalle.producto),
                    joinedload(AsignacionDetalle.asignacion).joinedload(Asignacion.empleado),
                )
                .filter(AsignacionDetalle.id == detalle_id)
                .first()
            )
            if detalle is None:
                return {"ok": False, "error": "Ese producto ya no está en la mercancía."}

            asignacion = detalle.asignacion
            if asignacion.estado == EstadoAsignacion.CERRADA:
                return {
                    "ok": False,
                    "error": (
                        "Este ciclo ya fue cerrado. Lo que quedó sin vender se maneja "
                        "como mercancía sobrante al asignarle la siguiente ruta."
                    ),
                }

            disponible = detalle.cantidad_disponible
            if cantidad > disponible:
                return {
                    "ok": False,
                    "error": (
                        f"El vendedor solo tiene {disponible} de {detalle.producto.nombre} "
                        f"en la mano. No puede devolver {cantidad}."
                    ),
                }

            producto = session.get(Producto, detalle.producto_id)
            if producto is None:
                return {"ok": False, "error": "Ese producto ya no existe en el inventario."}

            nombre_empleado = asignacion.empleado.nombre
            nota = (motivo or "").strip()
            texto_motivo = f"Devolución de {nombre_empleado}"
            if nota:
                texto_motivo += f": {nota}"

            detalle.cantidad_devuelta += cantidad
            registrar_movimiento(
                session, producto, TipoMovimiento.DEVOLUCION, cantidad,
                texto_motivo,
                asignacion_id=asignacion.id,
            )
            # Negativo para que "cuanto tenia el vendedor hasta el dia X", que se
            # reconstruye sumando estos movimientos, siga cuadrando despues de devolver.
            session.add(
                AsignacionMovimiento(
                    asignacion_id=asignacion.id,
                    producto_id=detalle.producto_id,
                    fecha=datetime.now(),
                    cantidad=-cantidad,
                    precio_unitario=detalle.precio_unitario,
                )
            )

            valor = cantidad * detalle.precio_unitario
            nombre_producto = producto.nombre
            session.commit()

        self.historial.registrar(
            TipoAccionHistorial.DEVOLUCION_INVENTARIO,
            f"{nombre_empleado} devolvió al inventario {cantidad} de {nombre_producto} "
            f"({_formato_moneda(valor)})" + (f" — {nota}" if nota else ""),
            nombre_empleado,
        )
        return {"ok": True}

    def obtener_sobrantes_pendientes(self, empleado_id: int) -> dict:
        """Mercancia que le quedo sobrando al vendedor en asignaciones ya cerradas y que
        todavia no se ha decidido si vuelve al inventario o pasa a la nueva asignacion."""
        with SessionLocal() as session:
            detalles = (
                session.query(AsignacionDetalle)
                .join(Asignacion)
                .options(joinedload(AsignacionDetalle.producto))
                .filter(
                    Asignacion.empleado_id == empleado_id,
                    Asignacion.estado == EstadoAsignacion.CERRADA,
                    AsignacionDetalle.cantidad_sobrante > 0,
                    AsignacionDetalle.sobrante_resuelto.is_(False),
                )
                .all()
            )
            items = [
                {
                    "detalle_id": d.id,
                    "producto_id": d.producto_id,
                    "nombre": d.producto.nombre,
                    "precio": d.precio_unitario,
                    "cantidad": d.cantidad_sobrante,
                }
                for d in detalles
            ]
            return {
                "existen": len(items) > 0,
                "items": items,
                "total_unidades": sum(i["cantidad"] for i in items),
                "total_valor": sum(i["cantidad"] * i["precio"] for i in items),
            }

    def resolver_sobrantes(self, empleado_id: int, accion: str) -> dict:
        """accion = 'nueva' -> pasan a la asignacion abierta del vendedor (cantidad_trasladada).
        accion = 'inventario' -> vuelven al stock del inventario general."""
        if accion not in ("nueva", "inventario"):
            return {"ok": False, "error": "Acción inválida."}

        with SessionLocal() as session:
            pendientes = (
                session.query(AsignacionDetalle)
                .join(Asignacion)
                .options(joinedload(AsignacionDetalle.producto))
                .filter(
                    Asignacion.empleado_id == empleado_id,
                    Asignacion.estado == EstadoAsignacion.CERRADA,
                    AsignacionDetalle.cantidad_sobrante > 0,
                    AsignacionDetalle.sobrante_resuelto.is_(False),
                )
                .all()
            )
            if not pendientes:
                return {"ok": True}

            nombre_empleado = session.get(Empleado, empleado_id).nombre
            total_unidades = sum(d.cantidad_sobrante for d in pendientes)
            total_valor = sum(d.cantidad_sobrante * d.precio_unitario for d in pendientes)

            if accion == "inventario":
                for d in pendientes:
                    producto = session.get(Producto, d.producto_id)
                    if producto is not None:
                        registrar_movimiento(
                            session, producto, TipoMovimiento.DEVOLUCION,
                            d.cantidad_sobrante,
                            f"Sobrante devuelto por {nombre_empleado}",
                        )
                    d.sobrante_resuelto = True
            else:
                asignacion_nueva = self._obtener_o_crear_asignacion(session, empleado_id)
                ahora = datetime.now()
                for d in pendientes:
                    detalle_nuevo = (
                        session.query(AsignacionDetalle)
                        .filter(
                            AsignacionDetalle.asignacion_id == asignacion_nueva.id,
                            AsignacionDetalle.producto_id == d.producto_id,
                        )
                        .first()
                    )
                    if detalle_nuevo is None:
                        detalle_nuevo = AsignacionDetalle(
                            asignacion_id=asignacion_nueva.id,
                            producto_id=d.producto_id,
                            cantidad_trasladada=0,
                            cantidad_nueva=0,
                            cantidad_vendida=0,
                            cantidad_sobrante=0,
                        )
                        session.add(detalle_nuevo)
                    # Viajan al precio al que el vendedor ya los debe: trasladarlos
                    # no puede revaluar una deuda que ya estaba contraida.
                    self._sumar_mercancia(
                        detalle_nuevo, d.cantidad_sobrante, d.precio_unitario, trasladada=True
                    )
                    d.sobrante_resuelto = True
                    session.add(
                        AsignacionMovimiento(
                            asignacion_id=asignacion_nueva.id,
                            producto_id=d.producto_id,
                            fecha=ahora,
                            cantidad=d.cantidad_sobrante,
                            precio_unitario=d.precio_unitario,
                        )
                    )

            session.commit()

        if accion == "inventario":
            self.historial.registrar(
                TipoAccionHistorial.DEVOLUCION_INVENTARIO,
                f"Se devolvió al inventario mercancía sobrante de {nombre_empleado} "
                f"({total_unidades} unidades, {_formato_moneda(total_valor)})",
                nombre_empleado,
            )
        else:
            self.historial.registrar(
                TipoAccionHistorial.TRASLADO_ASIGNACION,
                f"Se trasladó mercancía sobrante de {nombre_empleado} a su nueva asignación "
                f"({total_unidades} unidades, {_formato_moneda(total_valor)})",
                nombre_empleado,
            )
        return {"ok": True}

    def obtener_lista_hasta_fecha(self, empleado_id: int, fecha_iso: str) -> dict:
        """Productos acumulados por el vendedor en su asignacion mensual, sumando solo los
        movimientos ocurridos hasta (e incluyendo) la fecha dada."""
        fecha = date.fromisoformat(fecha_iso)
        fin_dia = datetime.combine(fecha, datetime.max.time())
        periodo = fecha.replace(day=1)

        with SessionLocal() as session:
            asignacion = asignacion_vigente(
                session.query(Asignacion).filter(
                    Asignacion.empleado_id == empleado_id, Asignacion.periodo == periodo
                )
            )
            if asignacion is None:
                return {"productos": [], "total_unidades": 0, "total_valor": 0.0}

            movimientos = (
                session.query(AsignacionMovimiento)
                .options(joinedload(AsignacionMovimiento.producto))
                .filter(
                    AsignacionMovimiento.asignacion_id == asignacion.id,
                    AsignacionMovimiento.fecha <= fin_dia,
                )
                .all()
            )

            cantidades: dict[int, int] = {}
            productos_por_id: dict[int, Producto] = {}
            for m in movimientos:
                cantidades[m.producto_id] = cantidades.get(m.producto_id, 0) + m.cantidad
                productos_por_id[m.producto_id] = m.producto

            items = [
                {
                    "producto_id": pid,
                    "nombre": productos_por_id[pid].nombre,
                    "precio": productos_por_id[pid].precio,
                    "cantidad": cantidad,
                }
                for pid, cantidad in cantidades.items()
                if cantidad > 0
            ]
            items.sort(key=lambda i: i["nombre"])

            return {
                "productos": items,
                "total_unidades": sum(i["cantidad"] for i in items),
                "total_valor": sum(i["cantidad"] * i["precio"] for i in items),
            }

    def ingreso_dia(self, empleado_id: int, fecha_iso: str) -> dict:
        """Movimientos de mercancia de un vendedor en un dia concreto, uno por uno.

        A diferencia de obtener_lista_hasta_fecha, que devuelve el acumulado ya
        sumado, aqui cada entrega y cada devolucion va por separado: si un dia
        entraron 10 unidades de un producto y se devolvieron 4, se ven las dos
        cosas y no un neto de 6. Las devoluciones se guardan como movimientos
        negativos (ver registrar_devolucion), asi que el signo es lo que las
        distingue.

        Trae ademas los datos de la empresa porque esta lista se imprime como
        comprobante del dia, y ese papel necesita el membrete. No pasa por
        recibo_controller a proposito: alli el recibo se numera y se guarda, y
        un ingreso diario no es un recibo aparte del ciclo.
        """
        fecha = date.fromisoformat(fecha_iso)
        inicio_dia = datetime.combine(fecha, datetime.min.time())
        fin_dia = datetime.combine(fecha, datetime.max.time())

        with SessionLocal() as session:
            empleado = session.get(Empleado, empleado_id)
            if empleado is None:
                return {"ok": False, "error": "Ese vendedor ya no existe."}

            movimientos = (
                session.query(AsignacionMovimiento)
                .join(Asignacion, AsignacionMovimiento.asignacion_id == Asignacion.id)
                .options(joinedload(AsignacionMovimiento.producto))
                .filter(
                    Asignacion.empleado_id == empleado_id,
                    AsignacionMovimiento.fecha >= inicio_dia,
                    AsignacionMovimiento.fecha <= fin_dia,
                )
                .order_by(AsignacionMovimiento.fecha)
                .all()
            )

            def fila(m: AsignacionMovimiento) -> dict:
                cantidad = abs(m.cantidad)
                return {
                    "hora": m.fecha.strftime("%H:%M"),
                    "codigo": m.producto.codigo,
                    "nombre": m.producto.nombre,
                    "cantidad": cantidad,
                    "precio": m.precio_unitario,
                    "total": round(cantidad * m.precio_unitario, 2),
                }

            ingresos = [fila(m) for m in movimientos if m.cantidad > 0]
            devoluciones = [fila(m) for m in movimientos if m.cantidad < 0]

            return {
                "ok": True,
                "vendedor": empleado.nombre,
                "documento": empleado.identificacion,
                "fecha": fecha.strftime("%d/%m/%Y"),
                "ingresos": ingresos,
                "devoluciones": devoluciones,
                "total_unidades": sum(i["cantidad"] for i in ingresos),
                "total_valor": round(sum(i["total"] for i in ingresos), 2),
                "devuelto_unidades": sum(d["cantidad"] for d in devoluciones),
                "devuelto_valor": round(sum(d["total"] for d in devoluciones), 2),
                "empresa": EMPRESA,
            }

    def exportar_excel(self, empleado_id: int, ruta: str) -> dict:
        from openpyxl import Workbook
        from openpyxl.styles import Font

        with SessionLocal() as session:
            asignacion = asignacion_vigente(
                session.query(Asignacion)
                .options(
                    joinedload(Asignacion.detalles).joinedload(AsignacionDetalle.producto),
                    joinedload(Asignacion.empleado),
                )
                .filter(Asignacion.empleado_id == empleado_id, Asignacion.periodo.in_(periodos_vigentes()))
            )
            if asignacion is None:
                return {"ok": False, "error": "No hay mercancía asignada para este vendedor."}

            detalles = [d for d in asignacion.detalles if _cantidad_total(d) > 0]
            if not detalles:
                return {"ok": False, "error": "No hay mercancía asignada para este vendedor."}

            wb = Workbook()
            ws = wb.active
            ws.title = "Mercancía asignada"

            ws.append([f"Mercancía asignada - {asignacion.empleado.nombre}"])
            ws["A1"].font = Font(bold=True, size=14)
            fecha_txt = asignacion.fecha_limite.strftime("%d/%m/%Y") if asignacion.fecha_limite else "Sin definir"
            ws.append([f"Fecha límite de devolución: {fecha_txt}"])
            ws.append([])

            encabezado_fila = ws.max_row + 1
            ws.append(["Producto", "Cantidad", "Precio unitario", "Subtotal"])
            for cell in ws[encabezado_fila]:
                cell.font = Font(bold=True)

            total_unidades = 0
            total_valor = 0.0
            for d in detalles:
                cantidad = _cantidad_total(d)
                subtotal = cantidad * d.precio_unitario
                total_unidades += cantidad
                total_valor += subtotal
                ws.append([d.producto.nombre, cantidad, d.precio_unitario, subtotal])

            ws.append([])
            fila_total = ws.max_row + 1
            ws.append(["Total", total_unidades, "", total_valor])
            for cell in ws[fila_total]:
                cell.font = Font(bold=True)

            anchos = {"A": 38, "B": 12, "C": 16, "D": 16}
            for columna, ancho in anchos.items():
                ws.column_dimensions[columna].width = ancho

            try:
                wb.save(ruta)
            except OSError as error:
                return {"ok": False, "error": f"No se pudo guardar el archivo: {error}"}

            return {"ok": True}

    def eliminar_detalle(self, detalle_id: int) -> dict:
        """Borra un renglon recien agregado por error y regresa todo al inventario.

        Solo sirve mientras nada haya pasado con ese producto. Apenas hay ventas,
        devoluciones o sobrante de por medio, borrar el renglon perderia el rastro
        de esos movimientos: para esos casos esta registrar_devolucion."""
        with SessionLocal() as session:
            detalle = session.get(AsignacionDetalle, detalle_id)
            if detalle is None:
                return {"ok": False, "error": "Ese producto ya no está en la mercancía."}

            if detalle.cantidad_vendida or detalle.cantidad_devuelta or detalle.cantidad_sobrante:
                return {
                    "ok": False,
                    "error": (
                        "Este producto ya tiene movimientos registrados. Usa "
                        "\"Devolver al inventario\" para regresar lo que quede sin vender."
                    ),
                }

            producto = session.get(Producto, detalle.producto_id)
            if producto is not None:
                registrar_movimiento(
                    session, producto, TipoMovimiento.DEVOLUCION, detalle.cantidad_recibida,
                    "Se quitó el producto de la asignación",
                    asignacion_id=detalle.asignacion_id,
                )
            session.delete(detalle)
            session.commit()
        return {"ok": True}
