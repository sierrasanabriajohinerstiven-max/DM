"""Libro unico de recibos.

Las facturas a clientes y las entregas de mercancia a vendedores comparten una
sola serie de numeracion y viven en la misma lista, para poder consultarlas por
numero sin importar de que tipo sean. La descripcion es lo que las distingue.
"""

from datetime import datetime

from sqlalchemy.orm import joinedload

from config import EMPRESA
from database.db import SessionLocal
from models.asignacion import Asignacion
from models.asignacion_detalle import AsignacionDetalle
from models.asignacion_movimiento import AsignacionMovimiento
from models.consecutivo import siguiente_numero
from models.entrega_mercancia import EntregaMercancia
from models.recibo import Recibo, TipoRecibo
from models.venta import Venta, TipoPago
from controllers.cartera_controller import cuentas_asignacion
from controllers.venta_controller import VentaController, ETIQUETAS_PAGO
from utils.fechas import etiquetas_de_ciclos
from utils.numero_a_letras import pesos_en_letras

ETIQUETAS_TIPO = {
    TipoRecibo.VENTA: "Venta",
    TipoRecibo.ENTREGA_VENDEDOR: "Entrega a vendedor",
}

TITULO_ENTREGA = "ENTREGA DE MERCANCÍA No."
ROTULO_ENTREGA = "ENTREGADO POR:"
# Quien firma no es un cliente sino el vendedor que recibe la mercancia.
ROTULO_FIRMA_ENTREGA = "FIRMA DE QUIEN RECIBE"


class ReciboController:
    def __init__(self):
        self.venta_controller = VentaController()

    # ------------------------------------------------------------------ listado

    def listar(self, filtros: dict | None = None) -> list[dict]:
        """Todos los recibos emitidos, del mas reciente al mas antiguo.

        Filtros: tipo, numero, empleado_id, desde, hasta.
        """
        filtros = filtros or {}

        with SessionLocal() as session:
            consulta = session.query(Recibo).options(
                joinedload(Recibo.venta).joinedload(Venta.cliente),
                joinedload(Recibo.venta).joinedload(Venta.empleado),
                joinedload(Recibo.venta).joinedload(Venta.detalles),
                joinedload(Recibo.asignacion).joinedload(Asignacion.empleado),
                joinedload(Recibo.asignacion).joinedload(Asignacion.detalles),
                joinedload(Recibo.asignacion).joinedload(Asignacion.entregas),
                joinedload(Recibo.entrega).joinedload(EntregaMercancia.movimientos),
                joinedload(Recibo.entrega)
                .joinedload(EntregaMercancia.asignacion)
                .joinedload(Asignacion.empleado),
            )

            if filtros.get("tipo"):
                consulta = consulta.filter(Recibo.tipo == TipoRecibo(filtros["tipo"]))
            if filtros.get("numero"):
                consulta = consulta.filter(Recibo.numero == int(filtros["numero"]))
            if filtros.get("desde"):
                consulta = consulta.filter(Recibo.fecha >= datetime.fromisoformat(filtros["desde"]))
            if filtros.get("hasta"):
                fin = datetime.fromisoformat(filtros["hasta"]).replace(hour=23, minute=59, second=59)
                consulta = consulta.filter(Recibo.fecha <= fin)

            recibos = consulta.order_by(Recibo.numero.desc()).all()

            # El vendedor y la forma de pago se leen por caminos distintos segun el
            # tipo, asi que se filtran en Python en vez de armar un OR sobre dos joins.
            empleado_id = filtros.get("empleado_id")
            forma_pago = ETIQUETAS_PAGO.get(TipoPago(filtros["tipo_pago"])) if filtros.get("tipo_pago") else None

            resultado = []
            for r in recibos:
                fila = self._fila(r)
                if fila is None:
                    continue
                if empleado_id and fila["empleado_id"] != int(empleado_id):
                    continue
                if forma_pago and fila["forma_pago"] != forma_pago:
                    continue
                resultado.append(fila)

            return resultado

    def _fila(self, recibo: Recibo) -> dict | None:
        base = {
            "numero": f"{recibo.numero:04d}",
            "numero_crudo": recibo.numero,
            "tipo": recibo.tipo.value,
            "tipo_etiqueta": ETIQUETAS_TIPO[recibo.tipo],
            "fecha": recibo.fecha.strftime("%d/%m/%Y"),
            "descripcion": recibo.descripcion,
            "venta_id": recibo.venta_id,
            "asignacion_id": recibo.asignacion_id,
            "entrega_id": recibo.entrega_id,
        }

        if recibo.tipo == TipoRecibo.VENTA:
            venta = recibo.venta
            if venta is None:
                return None  # la venta se borro; el numero queda usado pero sin detalle
            total = sum(d.cantidad * d.precio_unitario for d in venta.detalles)
            recibido = venta.monto_efectivo + venta.monto_electronico
            return {
                **base,
                "contraparte": venta.cliente.nombre,
                "empleado_id": venta.empleado_id,
                "vendedor": venta.empleado.nombre if venta.empleado else EMPRESA["nombre"],
                "forma_pago": ETIQUETAS_PAGO[venta.tipo_pago],
                "unidades": sum(d.cantidad for d in venta.detalles),
                "total": round(total, 2),
                "recibido": round(recibido, 2),
                "pendiente": round(max(0.0, total - recibido), 2),
            }

        # Recibo de una entrega concreta: sus cifras son las de esa salida, no las
        # de la cuenta del vendedor. Lo entregado ese dia se debe entero, porque
        # los abonos van contra la asignacion y no contra un papel suelto.
        if recibo.entrega_id is not None:
            entrega = recibo.entrega
            if entrega is None:
                return None
            unidades = sum(m.cantidad for m in entrega.movimientos)
            total = sum(m.cantidad * m.precio_unitario for m in entrega.movimientos)
            return {
                **base,
                "contraparte": entrega.asignacion.empleado.nombre,
                "empleado_id": entrega.asignacion.empleado_id,
                "vendedor": EMPRESA["nombre"],
                "forma_pago": "Crédito",
                "unidades": unidades,
                "total": round(total, 2),
                "recibido": 0.0,
                "pendiente": round(total, 2),
            }

        asignacion = recibo.asignacion
        if asignacion is None:
            return None
        cuentas = cuentas_asignacion(asignacion)
        return {
            **base,
            "contraparte": asignacion.empleado.nombre,
            "empleado_id": asignacion.empleado_id,
            "vendedor": EMPRESA["nombre"],
            "forma_pago": "Crédito",
            "unidades": sum(d.cantidad_recibida for d in asignacion.detalles),
            "total": cuentas["recibido"],
            "recibido": cuentas["abonado"],
            "pendiente": max(0.0, cuentas["saldo"]),
        }

    # -------------------------------------------------------------- impresion

    def datos_entrega(self, asignacion_id: int) -> dict:
        """Recibo de la mercancia entregada a un vendedor, con la forma que espera
        la plantilla de la factura. El numero se asigna la primera vez y se guarda."""
        with SessionLocal() as session:
            asignacion = (
                session.query(Asignacion)
                .options(
                    joinedload(Asignacion.detalles).joinedload(AsignacionDetalle.producto),
                    joinedload(Asignacion.empleado),
                    joinedload(Asignacion.entregas),
                )
                .filter(Asignacion.id == asignacion_id)
                .first()
            )
            if asignacion is None:
                return {"ok": False, "error": "No se encontró la asignación."}

            # Va con lo recibido, nunca con lo que queda a cargo: este papel es el que
            # firmo el vendedor el dia de la entrega. Si devuelve mercancia despues,
            # eso baja su saldo en Cartera, pero el recibo impreso no puede cambiar.
            items = [
                {
                    "codigo": d.producto.codigo,
                    "nombre": d.producto.nombre,
                    "descripcion": d.producto.descripcion,
                    "cantidad": d.cantidad_recibida,
                    "precio_unitario": d.precio_unitario,
                    "total": round(d.cantidad_recibida * d.precio_unitario, 2),
                }
                for d in asignacion.detalles
                if d.cantidad_recibida > 0
            ]
            if not items:
                return {"ok": False, "error": "Este ciclo no tiene mercancía entregada."}

            total = sum(i["total"] for i in items)
            vendedor = asignacion.empleado
            ciclo = self._etiqueta_ciclo(session, asignacion)

            if asignacion.consecutivo is None:
                asignacion.consecutivo = siguiente_numero(session)
                session.add(
                    Recibo(
                        numero=asignacion.consecutivo,
                        tipo=TipoRecibo.ENTREGA_VENDEDOR,
                        fecha=asignacion.fecha_creacion or datetime.now(),
                        descripcion=f"Entrega de mercancía a {vendedor.nombre} · {ciclo}",
                        asignacion_id=asignacion.id,
                    )
                )
                session.commit()

            fecha = asignacion.fecha_creacion or datetime.now()
            ciudad = f"{vendedor.municipio} ({vendedor.departamento})" if vendedor.municipio else ""

            return {
                "ok": True,
                "empresa": EMPRESA,
                "titulo_numero": TITULO_ENTREGA,
                "rotulo_vendedor": ROTULO_ENTREGA,
                "rotulo_firma": ROTULO_FIRMA_ENTREGA,
                "consecutivo": f"{asignacion.consecutivo:04d}",
                "fecha": {
                    "dia": f"{fecha.day:02d}",
                    "mes": f"{fecha.month:02d}",
                    "anio": str(fecha.year),
                },
                # En este documento el vendedor es quien recibe la mercancia.
                "cliente": {
                    "nombre": vendedor.nombre,
                    "documento": vendedor.identificacion,
                    "telefono": vendedor.telefono or "",
                    "ciudad": ciudad,
                    "barrio": vendedor.barrio or "",
                    "direccion": vendedor.direccion or "",
                },
                "vendedor": EMPRESA["nombre"],
                "forma_pago": "Crédito",
                "items": items,
                "total": round(total, 2),
                "total_letras": pesos_en_letras(total),
            }

    def datos_entrega_lote(self, entrega_id: int) -> dict:
        """Recibo de UNA entrega: solo lo que salio ese dia, a los precios de ese dia.

        La asignacion es la cuenta acumulada del vendedor y no sirve como papel:
        repetiria en cada entrega todo lo de las anteriores. Este documento es el
        que se firma el dia que la mercancia cambia de manos.
        """
        with SessionLocal() as session:
            entrega = (
                session.query(EntregaMercancia)
                .options(
                    joinedload(EntregaMercancia.movimientos).joinedload(
                        AsignacionMovimiento.producto
                    ),
                    joinedload(EntregaMercancia.asignacion).joinedload(Asignacion.empleado),
                )
                .filter(EntregaMercancia.id == entrega_id)
                .first()
            )
            if entrega is None:
                return {"ok": False, "error": "No se encontró la entrega."}

            items = [
                {
                    "codigo": m.producto.codigo,
                    "nombre": m.producto.nombre,
                    "descripcion": m.producto.descripcion,
                    "cantidad": m.cantidad,
                    "precio_unitario": m.precio_unitario,
                    "total": round(m.cantidad * m.precio_unitario, 2),
                }
                for m in sorted(entrega.movimientos, key=lambda m: m.producto.nombre)
                if m.cantidad > 0
            ]
            if not items:
                return {"ok": False, "error": "Esta entrega no tiene mercancía."}

            asignacion = entrega.asignacion
            vendedor = asignacion.empleado
            ciclo = self._etiqueta_ciclo(session, asignacion)

            if entrega.consecutivo is None:
                entrega.consecutivo = siguiente_numero(session)
                session.add(
                    Recibo(
                        numero=entrega.consecutivo,
                        tipo=TipoRecibo.ENTREGA_VENDEDOR,
                        fecha=entrega.fecha,
                        descripcion=f"Entrega de mercancía a {vendedor.nombre} · {ciclo}",
                        entrega_id=entrega.id,
                    )
                )
                session.commit()

            total = sum(i["total"] for i in items)
            ciudad = f"{vendedor.municipio} ({vendedor.departamento})" if vendedor.municipio else ""

            return {
                "ok": True,
                "empresa": EMPRESA,
                "titulo_numero": TITULO_ENTREGA,
                "rotulo_vendedor": ROTULO_ENTREGA,
                "rotulo_firma": ROTULO_FIRMA_ENTREGA,
                "consecutivo": f"{entrega.consecutivo:04d}",
                "fecha": {
                    "dia": f"{entrega.fecha.day:02d}",
                    "mes": f"{entrega.fecha.month:02d}",
                    "anio": str(entrega.fecha.year),
                },
                # En este documento el vendedor es quien recibe la mercancia.
                "cliente": {
                    "nombre": vendedor.nombre,
                    "documento": vendedor.identificacion,
                    "telefono": vendedor.telefono or "",
                    "ciudad": ciudad,
                    "barrio": vendedor.barrio or "",
                    "direccion": vendedor.direccion or "",
                },
                "vendedor": EMPRESA["nombre"],
                "forma_pago": "Crédito",
                "items": items,
                "total": round(total, 2),
                "total_letras": pesos_en_letras(total),
            }

    @staticmethod
    def _etiqueta_ciclo(session, asignacion: Asignacion) -> str:
        hermanas = (
            session.query(Asignacion)
            .filter(Asignacion.empleado_id == asignacion.empleado_id)
            .order_by(Asignacion.id)
            .all()
        )
        return etiquetas_de_ciclos([(a.id, a.periodo) for a in hermanas])[asignacion.id]

    def datos_impresion(self, numero: int) -> dict:
        """Datos de impresion de cualquier recibo, sea venta o entrega."""
        with SessionLocal() as session:
            recibo = session.get(Recibo, int(numero))
            if recibo is None:
                return {"ok": False, "error": f"No existe el recibo N.º {numero}."}
            tipo = recibo.tipo
            venta_id, asignacion_id, entrega_id = (
                recibo.venta_id,
                recibo.asignacion_id,
                recibo.entrega_id,
            )

        if tipo == TipoRecibo.VENTA:
            return self.venta_controller.datos_factura(venta_id)
        # Los recibos viejos numeran la asignacion entera y se reimprimen tal cual
        # salieron; los nuevos, una entrega.
        if entrega_id is not None:
            return self.datos_entrega_lote(entrega_id)
        return self.datos_entrega(asignacion_id)
