"""Libro unico de recibos.

Las facturas a clientes y los abonos comparten una sola serie de numeracion y
viven en la misma lista, para poder consultarlas por numero sin importar de
que tipo sean. La descripcion es lo que las distingue.
"""

from datetime import datetime

from sqlalchemy import func
from sqlalchemy.orm import joinedload

from config import EMPRESA
from database.db import SessionLocal
from models.abono_cliente import AbonoCliente
from models.deuda import Deuda, EstadoDeuda
from models.devolucion import Devolucion
from models.consecutivo import siguiente_numero, siguiente_numero_listado
from models.recibo import Recibo, TipoRecibo
from models.venta import Venta, TipoPago
from controllers.venta_controller import VentaController, ETIQUETAS_PAGO
from utils.numero_a_letras import pesos_en_letras

ETIQUETAS_TIPO = {
    TipoRecibo.VENTA: "Venta",
    TipoRecibo.ABONO_CLIENTE: "Abono",
    TipoRecibo.DEVOLUCION: "Devolución",
}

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

        Filtros: tipo, numero, desde, hasta, tipo_pago.
        """
        filtros = filtros or {}

        with SessionLocal() as session:
            consulta = session.query(Recibo).options(
                joinedload(Recibo.venta).joinedload(Venta.cliente),
                joinedload(Recibo.venta).joinedload(Venta.detalles),
                joinedload(Recibo.abono_cliente).joinedload(AbonoCliente.cliente),
                joinedload(Recibo.devolucion).joinedload(Devolucion.venta).joinedload(Venta.cliente),
                joinedload(Recibo.devolucion).joinedload(Devolucion.detalles),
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
            pendientes = self._pendiente_por_venta(session)

            forma_pago = ETIQUETAS_PAGO.get(TipoPago(filtros["tipo_pago"])) if filtros.get("tipo_pago") else None

            resultado = []
            for r in recibos:
                fila = self._fila(r, pendientes)
                if fila is None:
                    continue
                if forma_pago and fila["forma_pago"] != forma_pago:
                    continue
                resultado.append(fila)

            return resultado

    @staticmethod
    def _pendiente_por_venta(session) -> dict[int, float]:
        """Lo que todavia se debe de cada venta, sacado de las deudas vivas (las
        mismas que ve la cartera). Calcularlo como 'total menos lo cobrado al vender'
        dejaba la factura con su saldo completo aunque el cliente ya la hubiera
        pagado con abonos."""
        filas = (
            session.query(
                Deuda.venta_id,
                func.sum(
                    Deuda.cantidad * Deuda.precio_unitario - Deuda.monto_pagado - Deuda.monto_devuelto
                ),
            )
            .filter(Deuda.estado == EstadoDeuda.PENDIENTE, Deuda.venta_id.isnot(None))
            .group_by(Deuda.venta_id)
            .all()
        )
        return {venta_id: round(float(saldo or 0), 2) for venta_id, saldo in filas}

    def _fila(self, recibo: Recibo, pendientes: dict[int, float]) -> dict | None:
        base = {
            "numero": f"{recibo.numero:04d}",
            "numero_crudo": recibo.numero,
            "tipo": recibo.tipo.value,
            "tipo_etiqueta": ETIQUETAS_TIPO[recibo.tipo],
            "fecha": recibo.fecha.strftime("%d/%m/%Y"),
            "descripcion": recibo.descripcion,
            "venta_id": recibo.venta_id,
            "abono_cliente_id": recibo.abono_cliente_id,
        }

        if recibo.tipo == TipoRecibo.VENTA:
            venta = recibo.venta
            if venta is None:
                return None  # la venta se borro; el numero queda usado pero sin detalle
            total = sum(d.cantidad * d.precio_unitario for d in venta.detalles)
            # "recibido" es lo cobrado AL VENDER; los abonos posteriores bajan el
            # "pendiente" (ver _pendiente_por_venta), no este numero.
            recibido = venta.monto_efectivo + venta.monto_electronico
            pendiente = max(0.0, pendientes.get(venta.id, 0.0))
            return {
                **base,
                "contraparte": venta.cliente.nombre,
                "vendedor": EMPRESA["nombre"],
                "forma_pago": ETIQUETAS_PAGO[venta.tipo_pago],
                "unidades": sum(d.cantidad for d in venta.detalles),
                "total": round(total, 2),
                "recibido": round(recibido, 2),
                "pendiente": pendiente if pendiente > 0.01 else 0.0,
            }

        # Una devolucion es un documento aparte: la factura original no cambia.
        if recibo.tipo == TipoRecibo.DEVOLUCION:
            dev = recibo.devolucion
            if dev is None:
                return None
            return {
                **base,
                "contraparte": dev.venta.cliente.nombre,
                "vendedor": EMPRESA["nombre"],
                "forma_pago": "Devolución",
                "unidades": sum(d.cantidad for d in dev.detalles),
                "total": round(dev.valor, 2),
                "recibido": 0.0,
                "pendiente": 0.0,
                "reembolso": round(dev.reembolso, 2),
                "aplicado_a_deuda": round(dev.aplicado_a_deuda, 2),
            }

        # Un abono no mueve mercancia: mueve plata en sentido contrario. Se lista
        # con el monto como total y sin unidades.
        if recibo.abono_cliente_id is not None:
            abono = recibo.abono_cliente
            if abono is None:
                return None
            return {
                **base,
                "contraparte": abono.cliente.nombre,
                "vendedor": EMPRESA["nombre"],
                "forma_pago": "Abono",
                "unidades": 0,
                "total": round(abono.monto, 2),
                "recibido": round(abono.monto, 2),
                "pendiente": 0.0,
            }

        return None

    @staticmethod
    def totales(filas: list[dict]) -> dict:
        """Cifras del pie de la pantalla de recibos, sin mezclar peras con manzanas:
        lo facturado son SOLO las ventas (un abono o una devolucion no es una venta)."""
        ventas = [f for f in filas if f["tipo"] == TipoRecibo.VENTA.value]
        return {
            "facturado": round(sum(f["total"] for f in ventas), 2),
            "sin_cobrar": round(sum(f["pendiente"] for f in ventas), 2),
            "abonado": round(sum(f["total"] for f in filas if f["tipo"] == TipoRecibo.ABONO_CLIENTE.value), 2),
            "devuelto": round(sum(f["total"] for f in filas if f["tipo"] == TipoRecibo.DEVOLUCION.value), 2),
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
                .options(joinedload(AbonoCliente.cliente))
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
            ciudad = cliente.municipio or ""

            return self._documento_abono(
                consecutivo=abono.consecutivo,
                fecha=abono.fecha,
                quien={
                    "nombre": cliente.nombre,
                    "documento": cliente.identificacion or "",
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
        pendiente_hoy = sum(max(0.0, d.monto_pendiente) for d in lineas)
        consulta_posteriores = session.query(
            func.coalesce(func.sum(AbonoCliente.monto), 0.0)
        ).filter(AbonoCliente.cliente_id == abono.cliente_id, AbonoCliente.id > abono.id)
        if abono.venta_id:
            consulta_posteriores = consulta_posteriores.filter(
                AbonoCliente.venta_id == abono.venta_id
            )
        # Sin factura concreta el saldo es el de toda la cuenta: cuenta cualquier
        # abono posterior, sea a la factura que sea.
        posteriores = consulta_posteriores.scalar()
        despues = round(pendiente_hoy + float(posteriores or 0), 2)
        return round(despues + abono.monto, 2), despues

    def datos_impresion(self, numero: int) -> dict:
        """Datos de impresion de cualquier recibo, sea venta o abono."""
        with SessionLocal() as session:
            recibo = session.get(Recibo, int(numero))
            if recibo is None:
                return {"ok": False, "error": f"No existe el recibo N.º {numero}."}
            tipo = recibo.tipo
            venta_id = recibo.venta_id
            abono_cliente_id = recibo.abono_cliente_id

        if abono_cliente_id is not None:
            return self.datos_abono_cliente(abono_cliente_id)
        if tipo == TipoRecibo.VENTA:
            return self.venta_controller.datos_factura(venta_id)
        if tipo == TipoRecibo.DEVOLUCION:
            # La plantilla de impresion todavia no tiene un diseno para devoluciones.
            # El movimiento esta registrado; solo falta el papel.
            return {
                "ok": False,
                "error": (
                    f"La devolución N.º {int(numero):04d} quedó registrada, pero todavía no se puede "
                    "imprimir: la plantilla de factura aún no tiene un formato para devoluciones."
                ),
            }
        return {"ok": False, "error": f"No existe el recibo N.º {numero}."}
