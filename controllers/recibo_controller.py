"""Libro unico de recibos.

Las facturas a clientes y las entregas de mercancia a vendedores comparten una
sola serie de numeracion y viven en la misma lista, para poder consultarlas por
numero sin importar de que tipo sean. La descripcion es lo que las distingue.
"""

from datetime import datetime

from sqlalchemy import func
from sqlalchemy.orm import joinedload

from config import EMPRESA
from database.db import SessionLocal
from models.abono_cliente import AbonoCliente
from models.asignacion import Asignacion
from models.deuda import Deuda
from models.entrega_dinero import EntregaDinero
from models.asignacion_detalle import AsignacionDetalle
from models.asignacion_movimiento import AsignacionMovimiento
from models.consecutivo import siguiente_numero, siguiente_numero_listado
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
    TipoRecibo.ABONO_CLIENTE: "Abono",
    TipoRecibo.ABONO_VENDEDOR: "Abono",
}

TITULO_ENTREGA = "ENTREGA DE MERCANCÍA No."
ROTULO_ENTREGA = "ENTREGADO POR:"
# Quien firma no es un cliente sino el vendedor que recibe la mercancia.
ROTULO_FIRMA_ENTREGA = "FIRMA DE QUIEN RECIBE"

TITULO_ABONO = "RECIBO DE ABONO No."
# En un abono la plata va en sentido contrario: la firma la pone quien recibe
# el dinero, o sea la empresa, y el papel se lo lleva quien pago.
ROTULO_FIRMA_ABONO = "FIRMA DEL CLIENTE"

# Un abono no acredita una compra ni sirve como factura: acredita un pago hecho
# a cuenta de una que ya existe, y el papel tiene que decirlo.
LEGAL_ABONO = [
    "Este recibo de abono se emite como constancia del pago recibido a cuenta de la "
    "factura relacionada.",
    "Este documento no tiene efectos tributarios y no reemplaza la factura de venta.",
    "Conserve este documento, es la prueba de su abono y puede ser requerido para "
    "cualquier verificación.",
    "Responsable de IVA - Actividad económica principal: Fabricación y comercialización "
    "de jabones y detergentes.",
]


class ReciboController:
    def __init__(self):
        self.venta_controller = VentaController()

    # ------------------------------------------------------------------ listado

    def datos_listado(self) -> dict:
        """Cabecera del listado de ventas/facturas imprimible: numero, membrete
        y fecha. Mismo patron que ClienteController/ProductoController.datos_listado:
        las filas las arma la pantalla, que es la que sabe con que filtro se
        esta mirando."""
        with SessionLocal() as session:
            numero = siguiente_numero_listado(session)
            session.commit()

        hoy = datetime.now().date()
        return {
            "ok": True,
            "empresa": EMPRESA,
            "titulo": "LISTADO DE VENTAS",
            "consecutivo": f"{numero:04d}",
            "fecha": {
                "dia": f"{hoy.day:02d}",
                "mes": f"{hoy.month:02d}",
                "anio": str(hoy.year),
            },
        }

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
                joinedload(Recibo.abono_cliente).joinedload(AbonoCliente.cliente),
                joinedload(Recibo.abono_cliente).joinedload(AbonoCliente.empleado),
                joinedload(Recibo.entrega_dinero)
                .joinedload(EntregaDinero.asignacion)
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
            "abono_cliente_id": recibo.abono_cliente_id,
            "entrega_dinero_id": recibo.entrega_dinero_id,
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

        # Un abono no mueve mercancia: mueve plata en sentido contrario. Se lista
        # con el monto como total y sin unidades.
        if recibo.abono_cliente_id is not None or recibo.entrega_dinero_id is not None:
            if recibo.abono_cliente_id is not None:
                abono = recibo.abono_cliente
                if abono is None:
                    return None
                contraparte = abono.cliente.nombre
                empleado_id = abono.empleado_id
                cobrador = abono.empleado.nombre if abono.empleado else EMPRESA["nombre"]
            else:
                abono = recibo.entrega_dinero
                if abono is None:
                    return None
                contraparte = abono.asignacion.empleado.nombre
                empleado_id = abono.asignacion.empleado_id
                cobrador = EMPRESA["nombre"]
            return {
                **base,
                "contraparte": contraparte,
                "empleado_id": empleado_id,
                "vendedor": cobrador,
                "forma_pago": "Abono",
                "unidades": 0,
                "total": round(abono.monto, 2),
                "recibido": round(abono.monto, 2),
                "pendiente": 0.0,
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

    # ---------------------------------------------------------------- abonos

    def _documento_abono(
        self,
        *,
        consecutivo,
        fecha,
        quien: dict,
        concepto: str,
        monto: float,
        factura_numero: str,
        factura_fecha,
        pendiente: float,
        recibio: str,
        forma_pago: str = "Efectivo / Transferencia",
    ) -> dict:
        """El recibo de abono, con la factura que se esta pagando al lado.

        Es un documento aparte y no una factura con un renglon: lo que hay que
        leer de un abono es a que factura fue, cuanto entro y cuanto queda.
        """
        return {
            "ok": True,
            "tipo_documento": "abono",
            "empresa": {**EMPRESA, "legal": LEGAL_ABONO},
            "titulo_numero": TITULO_ABONO,
            "rotulo_vendedor": "VENDEDOR / COROCITO:",
            "rotulo_firma": "FIRMA DEL CLIENTE",
            "consecutivo": f"{consecutivo:04d}",
            "fecha": {
                "dia": f"{fecha.day:02d}",
                "mes": f"{fecha.month:02d}",
                "anio": str(fecha.year),
            },
            "cliente": quien,
            "vendedor": recibio,
            "forma_pago": forma_pago,
            # La linea del abono: la factura antecedente y el detalle del pago.
            "abonos": [
                {
                    "factura_numero": factura_numero,
                    "factura_fecha": self._fecha_partida(factura_fecha),
                    "concepto": concepto,
                    "valor": round(monto, 2),
                    "pendiente": round(pendiente, 2),
                }
            ],
            "total_abonado": round(monto, 2),
            "deuda_pendiente": round(pendiente, 2),
            "total": round(monto, 2),
            "total_letras": pesos_en_letras(monto),
        }

    @staticmethod
    def _fecha_partida(fecha) -> str:
        """dd / mm / aaaa, que es como se lee en el papel."""
        if fecha is None:
            return ""
        return f"{fecha.day:02d} / {fecha.month:02d} / {fecha.year}"

    def datos_abono_cliente(self, abono_id: int) -> dict:
        """Recibo del pago que un cliente hizo sobre una factura suya."""
        with SessionLocal() as session:
            abono = (
                session.query(AbonoCliente)
                .options(joinedload(AbonoCliente.cliente), joinedload(AbonoCliente.empleado))
                .filter(AbonoCliente.id == abono_id)
                .first()
            )
            if abono is None:
                return {"ok": False, "error": "No se encontró el abono."}

            cliente = abono.cliente
            factura = self._numero_de_venta(session, abono.venta_id)
            venta = session.get(Venta, abono.venta_id) if abono.venta_id else None
            concepto = (
                f"Abono a cuenta de factura No. {factura}"
                if factura
                else "Abono a cuenta de deuda pendiente"
            )

            if abono.consecutivo is None:
                abono.consecutivo = siguiente_numero(session)
                session.add(
                    Recibo(
                        numero=abono.consecutivo,
                        tipo=TipoRecibo.ABONO_CLIENTE,
                        fecha=abono.fecha,
                        descripcion=f"Abono de {cliente.nombre}",
                        abono_cliente_id=abono.id,
                    )
                )
                session.commit()

            antes, despues = self._deuda_alrededor_del_abono(session, abono)
            ciudad = f"{cliente.municipio} ({cliente.departamento})" if cliente.municipio else ""
            cobrador = abono.empleado.nombre if abono.empleado else EMPRESA["nombre"]

            return self._documento_abono(
                consecutivo=abono.consecutivo,
                fecha=abono.fecha,
                quien={
                    "nombre": cliente.nombre,
                    "documento": cliente.identificacion,
                    "telefono": cliente.telefono or "",
                    "ciudad": ciudad,
                    "barrio": cliente.barrio or "",
                    "direccion": cliente.direccion or "",
                },
                concepto=concepto,
                monto=abono.monto,
                factura_numero=factura,
                factura_fecha=venta.fecha if venta else None,
                pendiente=despues,
                recibio=cobrador,
            )

    def datos_abono_vendedor(self, entrega_dinero_id: int) -> dict:
        """Recibo del dinero que un vendedor entrega contra una de sus facturas."""
        with SessionLocal() as session:
            abono = (
                session.query(EntregaDinero)
                .options(
                    joinedload(EntregaDinero.asignacion).joinedload(Asignacion.empleado),
                    joinedload(EntregaDinero.entrega),
                )
                .filter(EntregaDinero.id == entrega_dinero_id)
                .first()
            )
            if abono is None:
                return {"ok": False, "error": "No se encontró el abono."}

            vendedor = abono.asignacion.empleado
            entrega = abono.entrega
            if entrega is None:
                concepto = "Abono a cuenta de la mercancía del mes"
                factura_numero = ""
            elif entrega.consecutivo:
                factura_numero = f"{entrega.consecutivo:04d}"
                concepto = f"Abono a cuenta de factura No. {factura_numero}"
            else:
                factura_numero = ""
                concepto = f"Abono a cuenta de la entrega del {entrega.fecha.strftime('%d/%m/%Y')}"

            if abono.consecutivo is None:
                abono.consecutivo = siguiente_numero(session)
                session.add(
                    Recibo(
                        numero=abono.consecutivo,
                        tipo=TipoRecibo.ABONO_VENDEDOR,
                        fecha=abono.fecha,
                        descripcion=f"Abono de {vendedor.nombre}",
                        entrega_dinero_id=abono.id,
                    )
                )
                session.commit()

            antes, despues = self._factura_alrededor_del_abono(session, abono)
            ciudad = f"{vendedor.municipio} ({vendedor.departamento})" if vendedor.municipio else ""

            return self._documento_abono(
                consecutivo=abono.consecutivo,
                fecha=abono.fecha,
                quien={
                    "nombre": vendedor.nombre,
                    "documento": vendedor.identificacion,
                    "telefono": vendedor.telefono or "",
                    "ciudad": ciudad,
                    "barrio": vendedor.barrio or "",
                    "direccion": vendedor.direccion or "",
                },
                concepto=concepto,
                monto=abono.monto,
                factura_numero=factura_numero,
                factura_fecha=entrega.fecha if entrega is not None else None,
                pendiente=despues,
                # Del lado del vendedor la plata la recibe la empresa.
                recibio=EMPRESA["nombre"],
            )

    @staticmethod
    def _numero_de_venta(session, venta_id) -> str:
        """Solo los digitos: la columna del recibo ya se titula «numero de factura»,
        y el concepto pone el «No.» por su cuenta."""
        if not venta_id:
            return ""
        venta = session.get(Venta, venta_id)
        return f"{venta.consecutivo:04d}" if venta and venta.consecutivo else ""

    @staticmethod
    def _deuda_alrededor_del_abono(session, abono: AbonoCliente) -> tuple[float, float]:
        """Cuanto debia el cliente de esa venta justo antes y despues del abono.

        Se reconstruye sumando los abonos posteriores al saldo de hoy: el papel
        tiene que decir lo que era cierto el dia que se pago, no lo de ahora.
        """
        lineas = (
            session.query(Deuda)
            .filter(Deuda.cliente_id == abono.cliente_id, Deuda.venta_id == abono.venta_id)
            .all()
            if abono.venta_id
            else session.query(Deuda).filter(Deuda.cliente_id == abono.cliente_id).all()
        )
        pendiente_hoy = sum(
            max(0.0, d.cantidad * d.precio_unitario - d.monto_pagado) for d in lineas
        )
        posteriores = (
            session.query(func.coalesce(func.sum(AbonoCliente.monto), 0.0))
            .filter(
                AbonoCliente.cliente_id == abono.cliente_id,
                AbonoCliente.venta_id == abono.venta_id,
                AbonoCliente.id > abono.id,
            )
            .scalar()
        )
        despues = round(pendiente_hoy + float(posteriores or 0), 2)
        return round(despues + abono.monto, 2), despues

    @staticmethod
    def _factura_alrededor_del_abono(session, abono: EntregaDinero) -> tuple[float, float]:
        """Lo que quedaba de esa factura de entrega antes y despues del abono."""
        entrega = abono.entrega
        if entrega is None:
            return 0.0, 0.0
        valor = sum(m.cantidad * m.precio_unitario for m in entrega.movimientos)
        hasta_aqui = (
            session.query(func.coalesce(func.sum(EntregaDinero.monto), 0.0))
            .filter(EntregaDinero.entrega_id == entrega.id, EntregaDinero.id <= abono.id)
            .scalar()
        )
        despues = round(valor - float(hasta_aqui or 0), 2)
        return round(despues + abono.monto, 2), despues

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
            abono_cliente_id = recibo.abono_cliente_id
            entrega_dinero_id = recibo.entrega_dinero_id

        if abono_cliente_id is not None:
            return self.datos_abono_cliente(abono_cliente_id)
        if entrega_dinero_id is not None:
            return self.datos_abono_vendedor(entrega_dinero_id)
        if tipo == TipoRecibo.VENTA:
            return self.venta_controller.datos_factura(venta_id)
        # Los recibos viejos numeran la asignacion entera y se reimprimen tal cual
        # salieron; los nuevos, una entrega.
        if entrega_id is not None:
            return self.datos_entrega_lote(entrega_id)
        return self.datos_entrega(asignacion_id)
