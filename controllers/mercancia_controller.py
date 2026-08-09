"""Como le fue a una remesa concreta.

Cartera responde "cuanto debe este vendedor" y Cierre responde "como cerramos el
mes". Falta la pregunta del medio: de esta mercancia que salio tal dia, que se
vendio, que volvio, cuanta plata produjo y cuanta quedo en la calle.

Todo sale de datos que ya existen; aqui solo se juntan alrededor de un ciclo.
"""

from sqlalchemy.orm import joinedload

from config import EMPRESA
from database.db import SessionLocal
from models.abono_cliente import AbonoCliente
from models.asignacion import Asignacion, EstadoAsignacion
from models.asignacion_detalle import AsignacionDetalle
from models.deuda import Deuda, EstadoDeuda
from models.venta import Venta, VentaDetalle
from controllers.cartera_controller import cuentas_asignacion
from utils.fechas import etiquetas_de_ciclos


class MercanciaController:
    def listar(self) -> list[dict]:
        """Todas las remesas, de la mas reciente a la mas antigua."""
        with SessionLocal() as session:
            asignaciones = (
                session.query(Asignacion)
                .options(
                    joinedload(Asignacion.detalles),
                    joinedload(Asignacion.entregas),
                    joinedload(Asignacion.empleado),
                )
                .order_by(Asignacion.id)
                .all()
            )
            etiquetas = etiquetas_de_ciclos([(a.id, a.periodo) for a in asignaciones])

            filas = []
            for a in asignaciones:
                cuentas = cuentas_asignacion(a)
                filas.append(
                    {
                        "asignacion_id": a.id,
                        "recibo": f"{a.consecutivo:04d}" if a.consecutivo else "—",
                        "vendedor": a.empleado.nombre,
                        "periodo": etiquetas[a.id],
                        "creada": a.fecha_creacion.strftime("%d/%m/%Y") if a.fecha_creacion else "",
                        "cerrada": a.estado == EstadoAsignacion.CERRADA,
                        "unidades": sum(d.cantidad_recibida for d in a.detalles),
                        **cuentas,
                    }
                )
            filas.reverse()
            return filas

    def detalle(self, asignacion_id: int) -> dict:
        with SessionLocal() as session:
            asignacion = (
                session.query(Asignacion)
                .options(
                    joinedload(Asignacion.detalles).joinedload(AsignacionDetalle.producto),
                    joinedload(Asignacion.entregas),
                    joinedload(Asignacion.empleado),
                )
                .filter(Asignacion.id == asignacion_id)
                .first()
            )
            if asignacion is None:
                return {"ok": False, "error": "No se encontró esa mercancía."}

            productos = []
            for d in asignacion.detalles:
                if d.cantidad_recibida <= 0:
                    continue
                # Un sobrante sin resolver no volvio a ninguna parte: sigue en manos
                # del vendedor esperando a que se decida si entra al inventario o
                # pasa a su siguiente ruta. Contarlo como devuelto seria mentir dos
                # veces, aqui y en la mercancia que se cree disponible en bodega.
                sobrante_pendiente = 0 if d.sobrante_resuelto else d.cantidad_sobrante
                productos.append(
                    {
                        "nombre": d.producto.nombre,
                        "codigo": d.producto.codigo,
                        "precio": d.precio_unitario,
                        "recibida": d.cantidad_recibida,
                        "vendida": d.cantidad_vendida,
                        "devuelta": d.cantidad_devuelta,
                        "sobrante": d.cantidad_sobrante,
                        "sobrante_resuelto": d.sobrante_resuelto,
                        "volvio": d.cantidad_devuelta + (d.cantidad_sobrante - sobrante_pendiente),
                        "en_poder": d.cantidad_disponible + sobrante_pendiente,
                        "valor": round(d.cantidad_recibida * d.precio_unitario, 2),
                    }
                )
            productos.sort(key=lambda p: p["valor"], reverse=True)

            # Las unidades se valoran al precio al que el vendedor recibio la
            # mercancia, no al de la venta: aqui se mide la remesa, no el margen.
            claves = ("recibida", "vendida", "volvio", "en_poder")
            unidades = {c: sum(p[c] for p in productos) for c in claves}
            valores = {
                c: round(sum(p[c] * p["precio"] for p in productos), 2) for c in claves
            }

            ventas = (
                session.query(Venta)
                .options(joinedload(Venta.cliente), joinedload(Venta.detalles))
                .filter(Venta.asignacion_id == asignacion_id)
                .order_by(Venta.fecha)
                .all()
            )

            lista_ventas = []
            facturado = 0.0
            cobrado = 0.0
            for v in ventas:
                total = sum(d.cantidad * d.precio_unitario for d in v.detalles)
                recibido = (v.monto_efectivo or 0.0) + (v.monto_electronico or 0.0)
                facturado += total
                cobrado += recibido
                lista_ventas.append(
                    {
                        "venta_id": v.id,
                        "consecutivo": f"{v.consecutivo:04d}",
                        "fecha": v.fecha.strftime("%d/%m/%Y"),
                        "cliente": v.cliente.nombre,
                        "unidades": sum(d.cantidad for d in v.detalles),
                        "total": round(total, 2),
                        "cobrado": round(recibido, 2),
                        "fiado": round(max(0.0, total - recibido), 2),
                    }
                )

            # Fiados de estas ventas que el cliente todavia no ha pagado. Se mira
            # lo que falta hoy, no lo que se fio: si ya abono, esa plata la tiene
            # el vendedor y deja de estar en la calle.
            ids_ventas = [v.id for v in ventas]
            por_cobrar = 0.0
            abonado_despues = 0.0
            if ids_ventas:
                por_cobrar = sum(
                    d.monto_pendiente
                    for d in session.query(Deuda)
                    .filter(Deuda.venta_id.in_(ids_ventas), Deuda.estado == EstadoDeuda.PENDIENTE)
                    .all()
                )
                abonado_despues = sum(
                    a.monto
                    for a in session.query(AbonoCliente)
                    .filter(AbonoCliente.venta_id.in_(ids_ventas))
                    .all()
                )

            cuentas = cuentas_asignacion(asignacion)
            etiquetas = etiquetas_de_ciclos(
                [
                    (a.id, a.periodo)
                    for a in session.query(Asignacion)
                    .filter(Asignacion.empleado_id == asignacion.empleado_id)
                    .order_by(Asignacion.id)
                    .all()
                ]
            )

            return {
                "ok": True,
                "asignacion_id": asignacion.id,
                "recibo": f"{asignacion.consecutivo:04d}" if asignacion.consecutivo else "—",
                "vendedor": {"id": asignacion.empleado_id, "nombre": asignacion.empleado.nombre},
                "empresa": EMPRESA["nombre"],
                "periodo": etiquetas.get(asignacion.id, ""),
                "creada": asignacion.fecha_creacion.strftime("%d/%m/%Y") if asignacion.fecha_creacion else "",
                "fecha_limite": asignacion.fecha_limite.strftime("%d/%m/%Y") if asignacion.fecha_limite else "",
                "cerrada": asignacion.estado == EstadoAsignacion.CERRADA,
                "productos": productos,
                "unidades": unidades,
                "valores": valores,
                "cuentas": cuentas,
                "ventas": lista_ventas,
                "plata": {
                    "facturado": round(facturado, 2),
                    "cobrado_de_contado": round(cobrado, 2),
                    "abonado_despues": round(abonado_despues, 2),
                    "por_cobrar": round(por_cobrar, 2),
                },
            }
