from datetime import date, datetime

from sqlalchemy import func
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
from models.consecutivo import Consecutivo, NOMBRE_FACTURA
from controllers.historial_controller import HistorialController
from utils.numero_a_letras import pesos_en_letras
from utils.fechas import etiquetas_de_ciclos

ETIQUETAS_PAGO = {TipoPago.CONTADO: "Contado", TipoPago.CREDITO: "Crédito"}


def _periodo_actual() -> date:
    return date.today().replace(day=1)


def _formato_moneda(valor: float) -> str:
    return f"${valor:,.0f}".replace(",", ".")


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

    def _siguiente_consecutivo(self, session) -> int:
        """Numero de la proxima factura. Solo sube: si se borra una venta, su
        numero no se reparte otra vez, porque esa factura ya la tiene el cliente."""
        contador = session.get(Consecutivo, NOMBRE_FACTURA)
        if contador is None:
            # Base que ya traia ventas: el contador arranca en la factura mas alta.
            maximo = session.query(func.max(Venta.consecutivo)).scalar() or 0
            contador = Consecutivo(nombre=NOMBRE_FACTURA, valor=maximo)
            session.add(contador)
            session.flush()

        contador.valor += 1
        return contador.valor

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
        """La asignacion elegida, o la del mes en curso si no se especifico ninguna."""
        consulta = session.query(Asignacion).options(
            joinedload(Asignacion.detalles).joinedload(AsignacionDetalle.producto)
        )
        if asignacion_id is not None:
            return consulta.filter(
                Asignacion.id == asignacion_id, Asignacion.empleado_id == empleado_id
            ).first()
        return consulta.filter(
            Asignacion.empleado_id == empleado_id, Asignacion.periodo == _periodo_actual()
        ).first()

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
                disponible = d.cantidad_nueva + d.cantidad_trasladada - d.cantidad_vendida - d.cantidad_sobrante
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
                disponible = (
                    (detalle.cantidad_nueva + detalle.cantidad_trasladada - detalle.cantidad_vendida - detalle.cantidad_sobrante)
                    if detalle
                    else 0
                )
                if cantidad > disponible:
                    nombre = detalle.producto.nombre if detalle else "el producto"
                    return {
                        "ok": False,
                        "error": f"No hay suficiente mercancía de {nombre} en poder del vendedor. Disponible: {disponible}.",
                    }

            siguiente = self._siguiente_consecutivo(session)

            venta = Venta(
                consecutivo=siguiente,
                empleado_id=empleado_id,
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

    def listar_ventas(self, filtros: dict | None = None) -> list[dict]:
        """Registro de ventas para la Cartera. Filtros opcionales: empleado_id,
        cliente_id, desde, hasta (ISO) y tipo_pago."""
        filtros = filtros or {}

        with SessionLocal() as session:
            consulta = session.query(Venta).options(
                joinedload(Venta.detalles).joinedload(VentaDetalle.producto),
                joinedload(Venta.cliente),
                joinedload(Venta.empleado),
            )

            if filtros.get("empleado_id"):
                consulta = consulta.filter(Venta.empleado_id == int(filtros["empleado_id"]))
            if filtros.get("cliente_id"):
                consulta = consulta.filter(Venta.cliente_id == int(filtros["cliente_id"]))
            if filtros.get("tipo_pago"):
                consulta = consulta.filter(Venta.tipo_pago == TipoPago(filtros["tipo_pago"]))
            if filtros.get("desde"):
                consulta = consulta.filter(Venta.fecha >= datetime.fromisoformat(filtros["desde"]))
            if filtros.get("hasta"):
                # El 'hasta' se entiende inclusive: se compara contra el final de ese dia.
                fin = datetime.fromisoformat(filtros["hasta"]).replace(
                    hour=23, minute=59, second=59
                )
                consulta = consulta.filter(Venta.fecha <= fin)

            ventas = consulta.order_by(Venta.fecha.desc(), Venta.id.desc()).all()

            resultado = []
            for v in ventas:
                total = sum(d.cantidad * d.precio_unitario for d in v.detalles)
                recibido = v.monto_efectivo + v.monto_electronico
                resultado.append(
                    {
                        "id": v.id,
                        "consecutivo": f"{v.consecutivo:04d}",
                        "fecha": v.fecha.strftime("%d/%m/%Y"),
                        "fecha_hora": v.fecha.strftime("%d/%m/%Y %H:%M"),
                        "vendedor": v.empleado.nombre,
                        "empleado_id": v.empleado_id,
                        "cliente": v.cliente.nombre,
                        "cliente_id": v.cliente_id,
                        "tipo_pago": v.tipo_pago.value,
                        "forma_pago": ETIQUETAS_PAGO[v.tipo_pago],
                        "monto_efectivo": v.monto_efectivo,
                        "monto_electronico": v.monto_electronico,
                        "recibido": round(recibido, 2),
                        "pendiente": round(max(0.0, total - recibido), 2),
                        "total": round(total, 2),
                        "unidades": sum(d.cantidad for d in v.detalles),
                        "productos": [
                            {
                                "codigo": d.producto.codigo,
                                "nombre": d.producto.nombre,
                                "descripcion": d.producto.descripcion,
                                "cantidad": d.cantidad,
                                "precio": d.precio_unitario,
                                "subtotal": round(d.cantidad * d.precio_unitario, 2),
                            }
                            for d in v.detalles
                        ],
                    }
                )
            return resultado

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
                    "descripcion": d.producto.descripcion,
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
                "vendedor": venta.empleado.nombre,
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
