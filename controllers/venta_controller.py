from datetime import datetime

from sqlalchemy.orm import joinedload

from config import EMPRESA
from database.db import SessionLocal
from models.cliente import Cliente
from models.venta import Venta, VentaDetalle, TipoPago
from models.deuda import Deuda, EstadoDeuda
from models.historial import TipoAccionHistorial
from models.consecutivo import siguiente_numero
from models.recibo import Recibo, TipoRecibo
from controllers.historial_controller import HistorialController
from controllers.cliente_controller import ClienteController
from models.producto import Producto
from models.movimiento_inventario import TipoMovimiento
from controllers.inventario_controller import registrar_movimiento
from utils.numero_a_letras import pesos_en_letras
from utils.bloqueo_clientes import deuda_vencida_de
from utils.numeros import LIMITE_CANTIDAD, LIMITE_DINERO, dinero, en_rango, repartir_proporcional
from controllers.configuracion_controller import dias_plazo_fiado

ETIQUETAS_PAGO = {TipoPago.CONTADO: "Contado", TipoPago.CREDITO: "Crédito"}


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


class VentaController:
    def __init__(self):
        self.historial = HistorialController()
        self.clientes = ClienteController()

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

        monto_efectivo = dinero(monto_efectivo)
        monto_electronico = dinero(monto_electronico)
        if monto_efectivo is None or monto_electronico is None:
            return {"ok": False, "error": "Los montos recibidos no son válidos."}

        # `cantidad` de cada item viene en la presentacion elegida (ej. "2"
        # canastillas), no en unidad base. cantidades_base acumula lo que de
        # verdad hay que descontar del stock, para poder validar por producto
        # aunque el mismo producto aparezca en dos lineas con presentaciones
        # distintas (ej. 3 unidades sueltas + 1 canastilla).
        #
        # Cada linea se normaliza antes de tocar nada: un factor negativo
        # SUMARIA stock al vender, y uno en cero vendería sin descontar.
        cantidades_base: dict[int, float] = {}
        lineas: list[dict] = []
        for item in items:
            try:
                producto_id = int(item["producto_id"])
            except (KeyError, TypeError, ValueError):
                return {"ok": False, "error": "Hay una línea de la venta sin producto válido."}
            cantidad_linea = en_rango(item.get("cantidad"), 0.0, LIMITE_CANTIDAD)
            if not cantidad_linea:      # None o 0
                return {"ok": False, "error": "Hay cantidades inválidas en la venta."}
            precio = dinero(item.get("precio_unitario"))
            if precio is None:
                return {"ok": False, "error": "Hay precios inválidos en la venta."}
            # Sin factor (None o ausente) es una venta en unidad base: factor 1. Un 0
            # explicito no es "sin factor", es un dato malo.
            factor_bruto = item.get("factor_presentacion")
            factor = en_rango(1 if factor_bruto is None else factor_bruto, 0.0, LIMITE_CANTIDAD)
            if not factor:
                return {"ok": False, "error": "Hay presentaciones con un factor inválido en la venta."}
            lineas.append({**item, "producto_id": producto_id, "cantidad": cantidad_linea,
                           "precio_unitario": precio, "factor_presentacion": factor})
            cantidades_base[producto_id] = (
                cantidades_base.get(producto_id, 0.0) + cantidad_linea * factor
            )
        items = lineas

        total_venta = sum(i["precio_unitario"] * i["cantidad"] for i in items)
        if total_venta > LIMITE_DINERO:
            return {"ok": False, "error": "El total de la venta es demasiado grande."}
        recibido = monto_efectivo + monto_electronico
        if recibido > total_venta + 0.01:
            return {"ok": False, "error": "El monto recibido no puede ser mayor al total de la venta."}
        pendiente = max(0.0, total_venta - recibido)

        with SessionLocal() as session:
            # Sin cliente elegido es una venta de mostrador (como en un
            # supermercado: no todo el que compra se registra). Pero si va a
            # quedar debiendo, alguien tiene que responder por eso, asi que ahi
            # si hace falta un cliente real.
            if not cliente_id:
                if pendiente > 0.01:
                    return {
                        "ok": False,
                        "error": "Si el cliente va a quedar debiendo, primero selecciona o registra un cliente.",
                    }
                cliente_id = self.clientes.obtener_o_crear_mostrador(session).id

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
                cliente_id=cliente_id,
                fecha=fecha_venta,
                tipo_pago=TipoPago.CONTADO if pendiente <= 0.01 else TipoPago.CREDITO,
                monto_efectivo=monto_efectivo,
                monto_electronico=monto_electronico,
            )
            session.add(venta)
            session.flush()

            # Lo que queda debiendo se reparte entre las lineas en proporcion a su valor y
            # las partes suman EXACTAMENTE lo pendiente (ver repartir_proporcional).
            pendientes_linea = repartir_proporcional(
                round(pendiente, 2), [i["precio_unitario"] * i["cantidad"] for i in items])

            for item, pendiente_linea in zip(items, pendientes_linea, strict=True):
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

                if pendiente_linea > 0:
                    session.add(
                        Deuda(
                            cliente_id=cliente_id,
                            producto_id=producto_id,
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
                )
                .filter(Venta.id == venta_id)
                .first()
            )
            if venta is None:
                return {"ok": False, "error": "No se encontró la venta."}

            cliente = venta.cliente
            ciudad = cliente.municipio or ""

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
                    "documento": cliente.identificacion or "",
                    "telefono": cliente.telefono or "",
                    "ciudad": ciudad,
                    "barrio": cliente.barrio or "",
                    "direccion": cliente.direccion or "",
                },
                "titulo_numero": "FACTURA DE VENTA No.",
                "rotulo_firma": "FIRMA DEL CLIENTE",
                "vendedor": EMPRESA["nombre"],
                "forma_pago": ETIQUETAS_PAGO[venta.tipo_pago],
                "items": items,
                "total": total,
                "total_letras": pesos_en_letras(total),
            }
