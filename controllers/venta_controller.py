from datetime import date, datetime

from sqlalchemy.orm import joinedload

from config import EMPRESA
from database.db import SessionLocal
from models.asignacion import Asignacion, EstadoAsignacion
from models.asignacion_detalle import AsignacionDetalle
from models.cliente import Cliente
from models.empleado import Empleado
from models.venta import Venta, VentaDetalle, TipoPago
from models.deuda import Deuda, EstadoDeuda
from models.historial import TipoAccionHistorial
from models.consecutivo import siguiente_numero
from models.recibo import Recibo, TipoRecibo
from controllers.historial_controller import HistorialController
from models.producto import Producto
from models.presentacion_producto import PresentacionProducto
from models.movimiento_inventario import TipoMovimiento
from controllers.inventario_controller import registrar_movimiento
from utils.numero_a_letras import pesos_en_letras
from utils.fechas import etiquetas_de_ciclos
from utils.ciclos import asignacion_vigente, periodos_vigentes
from utils.bloqueo_clientes import deuda_vencida_de
from controllers.configuracion_controller import dias_plazo_fiado

ETIQUETAS_PAGO = {TipoPago.CONTADO: "Contado", TipoPago.CREDITO: "Crédito"}


def _periodo_actual() -> date:
    return date.today().replace(day=1)


def _formato_moneda(valor: float) -> str:
    return f"${valor:,.0f}".replace(",", ".")


def _error_si_bloqueado(session, cliente_id: int) -> dict | None:
    """Corta la venta si el cliente esta bloqueado por mora.

    Se comprueba aqui, en el controlador, y no solo en la pantalla: la pantalla
    avisa, pero lo que impide la venta tiene que ser esto.
    """
    vencido = deuda_vencida_de(session, dias_plazo_fiado(session), cliente_id)
    if vencido <= 0:
        return None
    cliente = session.get(Cliente, cliente_id)
    nombre = cliente.nombre if cliente else "El cliente"
    return {
        "ok": False,
        "error": (
            f"{nombre} está bloqueado por mora: debe {_formato_moneda(vencido)} "
            "de plazos ya vencidos. Registra el abono para desbloquearlo."
        ),
    }


def _rango_periodo():
    inicio = _periodo_actual()
    if inicio.month == 12:
        fin = inicio.replace(year=inicio.year + 1, month=1)
    else:
        fin = inicio.replace(month=inicio.month + 1)
    return inicio, fin


class VentaController:
    def __init__(self):
        self.historial = HistorialController()

    def historial_cliente(self, cliente_id: int) -> list[dict]:
        """Todo lo que un cliente ha comprado, de lo mas reciente a lo mas viejo.

        Para el modulo de clientes: ver que le ha vendido la tienda a alguien sin
        tener que ir a buscarlo en el listado general de ventas."""
        with SessionLocal() as session:
            ventas = (
                session.query(Venta)
                .options(joinedload(Venta.detalles).joinedload(VentaDetalle.producto))
                .filter(Venta.cliente_id == cliente_id)
                .order_by(Venta.fecha.desc())
                .all()
            )
            return [
                {
                    "id": v.id,
                    "consecutivo": f"{v.consecutivo:04d}",
                    "fecha": v.fecha.strftime("%d/%m/%Y %H:%M"),
                    "tipo_pago": v.tipo_pago.value,
                    "total": sum(d.cantidad * d.precio_unitario for d in v.detalles),
                    "items": [
                        {
                            "producto": d.producto.nombre if d.producto else "",
                            "cantidad": d.cantidad,
                            "precio_unitario": d.precio_unitario,
                        }
                        for d in v.detalles
                    ],
                }
                for v in ventas
            ]

    def asignaciones_del_vendedor(self, empleado_id: int) -> list[dict]:
        """Ciclos de mercancia a los que se le puede afiliar una venta. Sirve para
        registrar recibos que el vendedor entrega dias despues, contra el mes correcto."""
        with SessionLocal() as session:
            asignaciones = (
                session.query(Asignacion)
                .filter(Asignacion.empleado_id == empleado_id)
                .order_by(Asignacion.id)
                .all()
            )
            etiquetas = etiquetas_de_ciclos([(a.id, a.periodo) for a in asignaciones])
            return [
                {
                    "id": a.id,
                    "periodo": a.periodo.isoformat(),
                    "etiqueta": etiquetas[a.id],
                    "creada": a.fecha_creacion.strftime("%d/%m/%Y") if a.fecha_creacion else "",
                    "cerrada": a.estado == EstadoAsignacion.CERRADA,
                }
                for a in reversed(asignaciones)
            ]

    def _asignacion_para_venta(self, session, empleado_id: int, asignacion_id: int | None):
        """La asignacion elegida, o la del mes en curso si no se especifico ninguna.

        Cuando el mes tiene varios ciclos hay que quedarse con el que sigue
        abierto: cargarle una venta a un ciclo ya cerrado le movería las cuentas
        despues de haberlas cuadrado."""
        consulta = session.query(Asignacion).options(
            joinedload(Asignacion.detalles).joinedload(AsignacionDetalle.producto)
        )
        if asignacion_id is not None:
            return consulta.filter(
                Asignacion.id == asignacion_id, Asignacion.empleado_id == empleado_id
            ).first()
        return asignacion_vigente(
            consulta.filter(
                Asignacion.empleado_id == empleado_id, Asignacion.periodo.in_(periodos_vigentes())
            )
        )

    def productos_disponibles(self, empleado_id: int, asignacion_id: int | None = None) -> list[dict]:
        """Mercancia que el vendedor todavia tiene en mano (asignada - vendida)."""
        with SessionLocal() as session:
            asignacion = self._asignacion_para_venta(session, empleado_id, asignacion_id)
            if asignacion is None or (
                asignacion_id is None and asignacion.estado == EstadoAsignacion.CERRADA
            ):
                return []
            resultado = []
            for d in asignacion.detalles:
                disponible = d.cantidad_disponible
                if disponible > 0:
                    resultado.append(
                        {
                            "producto_id": d.producto_id,
                            "codigo": d.producto.codigo,
                            "nombre": d.producto.nombre,
                            "descripcion": d.producto.descripcion,
                            "precio": d.producto.precio,
                            "disponible": disponible,
                        }
                    )
            return resultado

    def crear(
        self,
        empleado_id: int,
        cliente_id: int,
        monto_efectivo: float,
        monto_electronico: float,
        items: list[dict],
        asignacion_id: int | None = None,
        fecha_iso: str | None = None,
    ) -> dict:
        """Registra una venta. `asignacion_id` y `fecha_iso` permiten cargar recibos
        que el vendedor entrega dias despues, contra el ciclo y la fecha correctos."""
        if not items:
            return {"ok": False, "error": "La venta no tiene productos."}

        fecha_venta = datetime.now()
        if fecha_iso:
            try:
                fecha_venta = datetime.fromisoformat(fecha_iso)
            except ValueError:
                return {"ok": False, "error": "La fecha de la venta no es válida."}
            if fecha_venta > datetime.now():
                return {"ok": False, "error": "La venta no puede tener una fecha futura."}

        monto_efectivo = max(0.0, float(monto_efectivo))
        monto_electronico = max(0.0, float(monto_electronico))

        cantidades: dict[int, int] = {}
        for item in items:
            cantidad = int(item["cantidad"])
            if cantidad <= 0:
                return {"ok": False, "error": "Hay cantidades inválidas en la venta."}
            producto_id = int(item["producto_id"])
            cantidades[producto_id] = cantidades.get(producto_id, 0) + cantidad

        total_venta = sum(float(item["precio_unitario"]) * int(item["cantidad"]) for item in items)
        recibido = monto_efectivo + monto_electronico
        if recibido > total_venta + 0.01:
            return {"ok": False, "error": "El monto recibido no puede ser mayor al total de la venta."}
        pendiente = max(0.0, total_venta - recibido)

        with SessionLocal() as session:
            bloqueo = _error_si_bloqueado(session, cliente_id)
            if bloqueo:
                return bloqueo

            asignacion = self._asignacion_para_venta(session, empleado_id, asignacion_id)
            if asignacion is None:
                return {"ok": False, "error": "Este vendedor no tiene mercancía asignada este periodo."}
            # Cargar una venta a un mes ya cerrado cambiaria las cuentas de un cierre
            # que ya se firmo, asi que se bloquea aunque el ciclo se haya elegido a mano.
            if asignacion.estado == EstadoAsignacion.CERRADA:
                return {"ok": False, "error": "El mes de este vendedor ya fue cerrado."}

            detalles_por_producto = {d.producto_id: d for d in asignacion.detalles}

            for producto_id, cantidad in cantidades.items():
                detalle = detalles_por_producto.get(producto_id)
                disponible = detalle.cantidad_disponible if detalle else 0
                if cantidad > disponible:
                    nombre = detalle.producto.nombre if detalle else "el producto"
                    return {
                        "ok": False,
                        "error": f"No hay suficiente mercancía de {nombre} en poder del vendedor. Disponible: {disponible}.",
                    }

            siguiente = siguiente_numero(session)

            venta = Venta(
                consecutivo=siguiente,
                empleado_id=empleado_id,
                asignacion_id=asignacion.id,
                cliente_id=cliente_id,
                fecha=fecha_venta,
                tipo_pago=TipoPago.CONTADO if pendiente <= 0.01 else TipoPago.CREDITO,
                monto_efectivo=monto_efectivo,
                monto_electronico=monto_electronico,
            )
            session.add(venta)
            session.flush()

            fraccion_pendiente = (pendiente / total_venta) if total_venta > 0 else 0.0

            for item in items:
                producto_id = int(item["producto_id"])
                cantidad = int(item["cantidad"])
                precio_unitario = float(item["precio_unitario"])

                session.add(
                    VentaDetalle(
                        venta_id=venta.id,
                        producto_id=producto_id,
                        cantidad=cantidad,
                        precio_unitario=precio_unitario,
                    )
                )
                detalle = detalles_por_producto[producto_id]
                detalle.cantidad_vendida += cantidad

                pendiente_linea = round(cantidad * precio_unitario * fraccion_pendiente)
                if pendiente_linea > 0:
                    session.add(
                        Deuda(
                            cliente_id=cliente_id,
                            empleado_id=empleado_id,
                            producto_id=producto_id,
                            asignacion_detalle_id=detalle.id,
                            venta_id=venta.id,
                            cantidad=cantidad,
                            precio_unitario=pendiente_linea / cantidad,
                            fecha=fecha_venta.date(),
                            estado=EstadoDeuda.PENDIENTE,
                        )
                    )

            nombre_empleado = session.get(Empleado, empleado_id).nombre
            nombre_cliente = session.get(Cliente, cliente_id).nombre

            # Queda anotada en el libro unico, junto a las entregas a vendedores.
            session.add(
                Recibo(
                    numero=siguiente,
                    tipo=TipoRecibo.VENTA,
                    fecha=fecha_venta,
                    descripcion=f"Venta a {nombre_cliente} · vendió {nombre_empleado}",
                    venta_id=venta.id,
                )
            )

            session.commit()

            # Se leen antes de cerrar la sesion: el front los necesita para
            # imprimir la factura de la venta recien guardada.
            venta_id = venta.id
            consecutivo = venta.consecutivo

        if pendiente <= 0.01:
            detalle_pago = "pagó todo"
        elif recibido <= 0.01:
            detalle_pago = "no pagó nada"
        else:
            detalle_pago = f"pagó {_formato_moneda(recibido)}, quedó debiendo {_formato_moneda(pendiente)}"
        self.historial.registrar(
            TipoAccionHistorial.VENTA,
            f"{nombre_empleado} le vendió a {nombre_cliente} ({_formato_moneda(total_venta)}) — {detalle_pago}",
            f"{nombre_empleado}, {nombre_cliente}",
        )
        return {"ok": True, "venta_id": venta_id, "consecutivo": consecutivo}

    def crear_venta_directa(
        self,
        cliente_id: int,
        monto_efectivo: float,
        monto_electronico: float,
        items: list[dict],
        fecha_iso: str | None = None,
    ) -> dict:
        """Venta de la empresa al cliente, sin vendedor de por medio.

        El producto sale del inventario general y no de una mercancia asignada,
        y si queda saldo, la deuda es de la empresa: ningun vendedor responde
        por ella ni entra en su cierre de ruta."""
        if not items:
            return {"ok": False, "error": "La venta no tiene productos."}

        fecha_venta = datetime.now()
        if fecha_iso:
            try:
                fecha_venta = datetime.fromisoformat(fecha_iso)
            except ValueError:
                return {"ok": False, "error": "La fecha de la venta no es válida."}
            if fecha_venta > datetime.now():
                return {"ok": False, "error": "La venta no puede tener una fecha futura."}

        monto_efectivo = max(0.0, float(monto_efectivo))
        monto_electronico = max(0.0, float(monto_electronico))

        # `cantidad` de cada item viene en la presentacion elegida (ej. "2"
        # canastillas), no en unidad base. cantidades_base acumula lo que de
        # verdad hay que descontar del stock, para poder validar por producto
        # aunque el mismo producto aparezca en dos lineas con presentaciones
        # distintas (ej. 3 unidades sueltas + 1 canastilla).
        cantidades_base: dict[int, float] = {}
        for item in items:
            cantidad = float(item["cantidad"])
            if cantidad <= 0:
                return {"ok": False, "error": "Hay cantidades inválidas en la venta."}
            producto_id = int(item["producto_id"])
            factor = float(item.get("factor_presentacion") or 1)
            cantidades_base[producto_id] = cantidades_base.get(producto_id, 0.0) + cantidad * factor

        total_venta = sum(float(i["precio_unitario"]) * float(i["cantidad"]) for i in items)
        recibido = monto_efectivo + monto_electronico
        if recibido > total_venta + 0.01:
            return {"ok": False, "error": "El monto recibido no puede ser mayor al total de la venta."}
        pendiente = max(0.0, total_venta - recibido)

        with SessionLocal() as session:
            bloqueo = _error_si_bloqueado(session, cliente_id)
            if bloqueo:
                return bloqueo

            productos = {pid: session.get(Producto, pid) for pid in cantidades_base}
            for producto_id, cantidad_base in cantidades_base.items():
                producto = productos[producto_id]
                if producto is None:
                    return {"ok": False, "error": "Uno de los productos ya no existe."}
                if cantidad_base > producto.stock + 0.0001:
                    return {
                        "ok": False,
                        "error": f"No hay suficiente {producto.nombre} en inventario. Disponible: {producto.stock:g} {producto.unidad_texto}.",
                    }

            cliente = session.get(Cliente, cliente_id)
            if cliente is None:
                return {"ok": False, "error": "No se encontró el cliente."}

            siguiente = siguiente_numero(session)
            venta = Venta(
                consecutivo=siguiente,
                empleado_id=None,  # la vendió la empresa
                cliente_id=cliente_id,
                fecha=fecha_venta,
                tipo_pago=TipoPago.CONTADO if pendiente <= 0.01 else TipoPago.CREDITO,
                monto_efectivo=monto_efectivo,
                monto_electronico=monto_electronico,
            )
            session.add(venta)
            session.flush()

            fraccion_pendiente = (pendiente / total_venta) if total_venta > 0 else 0.0

            for item in items:
                producto_id = int(item["producto_id"])
                cantidad = float(item["cantidad"])
                precio_unitario = float(item["precio_unitario"])
                factor = float(item.get("factor_presentacion") or 1)
                presentacion_id = item.get("presentacion_id")
                presentacion_nombre = item.get("presentacion_nombre") or None

                session.add(
                    VentaDetalle(
                        venta_id=venta.id,
                        producto_id=producto_id,
                        cantidad=cantidad,
                        precio_unitario=precio_unitario,
                        presentacion_id=int(presentacion_id) if presentacion_id else None,
                        factor_presentacion=factor,
                        presentacion_nombre=presentacion_nombre,
                    )
                )
                # Sale del inventario general por el mismo camino que todo lo demas.
                # Siempre en unidad base: si se vendio 1 canastilla con factor 24,
                # lo que se descuenta son 24 unidades, no 1.
                registrar_movimiento(
                    session,
                    productos[producto_id],
                    TipoMovimiento.SALIDA_VENTA,
                    -(cantidad * factor),
                    f"Venta directa a {cliente.nombre}",
                )

                pendiente_linea = round(cantidad * precio_unitario * fraccion_pendiente)
                if pendiente_linea > 0:
                    session.add(
                        Deuda(
                            cliente_id=cliente_id,
                            empleado_id=None,
                            producto_id=producto_id,
                            asignacion_detalle_id=None,
                            venta_id=venta.id,
                            cantidad=cantidad,
                            precio_unitario=pendiente_linea / cantidad,
                            fecha=fecha_venta.date(),
                            estado=EstadoDeuda.PENDIENTE,
                        )
                    )

            nombre_cliente = cliente.nombre
            session.add(
                Recibo(
                    numero=siguiente,
                    tipo=TipoRecibo.VENTA,
                    fecha=fecha_venta,
                    descripcion=f"Venta directa a {nombre_cliente}",
                    venta_id=venta.id,
                )
            )

            session.commit()
            venta_id, consecutivo = venta.id, venta.consecutivo

        if pendiente <= 0.01:
            detalle_pago = "pagó todo"
        elif recibido <= 0.01:
            detalle_pago = "no pagó nada"
        else:
            detalle_pago = f"pagó {_formato_moneda(recibido)}, quedó debiendo {_formato_moneda(pendiente)}"
        self.historial.registrar(
            TipoAccionHistorial.VENTA,
            f"La empresa le vendió a {nombre_cliente} ({_formato_moneda(total_venta)}) — {detalle_pago}",
            nombre_cliente,
        )
        return {"ok": True, "venta_id": venta_id, "consecutivo": consecutivo}

    def datos_factura(self, venta_id: int) -> dict:
        """Todo lo que la plantilla necesita imprimir. Los campos sin dato van vacios."""
        with SessionLocal() as session:
            venta = (
                session.query(Venta)
                .options(
                    joinedload(Venta.detalles).joinedload(VentaDetalle.producto),
                    joinedload(Venta.cliente),
                    joinedload(Venta.empleado),
                )
                .filter(Venta.id == venta_id)
                .first()
            )
            if venta is None:
                return {"ok": False, "error": "No se encontró la venta."}

            cliente = venta.cliente
            ciudad = f"{cliente.municipio} ({cliente.departamento})" if cliente.municipio else ""

            items = [
                {
                    "codigo": d.producto.codigo,
                    "nombre": d.producto.nombre,
                    "descripcion": d.presentacion_nombre or d.producto.descripcion,
                    "cantidad": d.cantidad,
                    "precio_unitario": d.precio_unitario,
                    "total": d.cantidad * d.precio_unitario,
                }
                for d in venta.detalles
            ]
            total = sum(i["total"] for i in items)

            return {
                "ok": True,
                "empresa": EMPRESA,
                "consecutivo": f"{venta.consecutivo:04d}",
                "fecha": {
                    "dia": f"{venta.fecha.day:02d}",
                    "mes": f"{venta.fecha.month:02d}",
                    "anio": str(venta.fecha.year),
                },
                "cliente": {
                    "nombre": cliente.nombre,
                    "documento": cliente.identificacion,
                    "telefono": cliente.telefono or "",
                    "ciudad": ciudad,
                    "barrio": cliente.barrio or "",
                    "direccion": cliente.direccion or "",
                },
                "titulo_numero": "FACTURA DE VENTA No.",
                "rotulo_vendedor": "VENDEDOR / COROCITO:",
                "rotulo_firma": "FIRMA DEL CLIENTE",
                # Sin vendedor la venta es de la empresa, y asi sale impreso.
                "vendedor": venta.empleado.nombre if venta.empleado else EMPRESA["nombre"],
                "forma_pago": ETIQUETAS_PAGO[venta.tipo_pago],
                "items": items,
                "total": total,
                "total_letras": pesos_en_letras(total),
            }

    def resumen_por_empleado(self, empleado_id: int) -> dict:
        inicio, fin = _rango_periodo()
        with SessionLocal() as session:
            ventas = (
                session.query(Venta)
                .options(joinedload(Venta.detalles))
                .filter(Venta.empleado_id == empleado_id, Venta.fecha >= inicio, Venta.fecha < fin)
                .all()
            )
            total_vendido = 0.0
            total_cobrado = 0.0
            total_credito = 0.0
            clientes = set()
            for v in ventas:
                subtotal = sum(d.cantidad * d.precio_unitario for d in v.detalles)
                recibido = v.monto_efectivo + v.monto_electronico
                total_vendido += subtotal
                total_cobrado += recibido
                total_credito += max(0.0, subtotal - recibido)
                clientes.add(v.cliente_id)

            return {
                "numero_ventas": len(ventas),
                "total_vendido": total_vendido,
                "total_cobrado": total_cobrado,
                "total_credito": total_credito,
                "clientes_atendidos": len(clientes),
            }
