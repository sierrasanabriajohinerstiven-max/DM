from datetime import date

from sqlalchemy import func

from database.db import SessionLocal
from models.producto import Producto
from models.deuda import Deuda, EstadoDeuda
from models.cliente import Cliente
from models.empleado import Empleado
from models.asignacion import Asignacion
from models.asignacion_detalle import AsignacionDetalle



class DashboardController:
    def resumen(self) -> dict:
        with SessionLocal() as session:
            hoy = date.today()
            inicio_mes = hoy.replace(day=1)

            productos = session.query(Producto).all()
            inventario_total = sum(p.precio * p.stock for p in productos)

            deudas_pendientes = session.query(Deuda).filter(Deuda.estado == EstadoDeuda.PENDIENTE).all()
            deudas_pendientes_total = sum(d.precio_unitario * d.cantidad for d in deudas_pendientes)
            deudas_pendientes_clientes = len({d.cliente_id for d in deudas_pendientes})

            recaudado_mes = (
                session.query(func.sum(Deuda.precio_unitario * Deuda.cantidad))
                .filter(Deuda.estado == EstadoDeuda.PAGADA, Deuda.fecha_pago >= inicio_mes)
                .scalar()
                or 0
            )

            return {
                "ventas_hoy": {"monto": 0, "cantidad": 0},
                "ventas_mes": {"monto": 0, "cantidad": 0},
                "dinero_recaudado_mes": recaudado_mes,
                "deudas_pendientes": {
                    "monto": deudas_pendientes_total,
                    "clientes": deudas_pendientes_clientes,
                },
                "inventario_total": inventario_total,
            }

    def productos_bajo_stock(self) -> list[dict]:
        with SessionLocal() as session:
            productos = (
                session.query(Producto)
                .filter(Producto.stock < Producto.stock_minimo)
                .order_by(Producto.stock)
                .all()
            )
            return [
                {
                    "nombre": p.nombre,
                    "stock_actual": p.stock,
                    "mensaje": f"{p.nombre} está próximo a agotarse",
                }
                for p in productos
            ]

    def ultimas_asignaciones(self, limite: int = 6) -> list[dict]:
        with SessionLocal() as session:
            asignaciones = (
                session.query(Asignacion)
                .order_by(Asignacion.id.desc())
                .limit(limite)
                .all()
            )
            resultado = []
            for a in asignaciones:
                total_productos = len(a.detalles)
                # Es un registro de entregas: vale lo que se entrego ese dia, aunque
                # despues el vendedor haya devuelto parte.
                valor_total = sum(d.cantidad_recibida * d.precio_unitario for d in a.detalles)
                resultado.append(
                    {
                        "fecha": a.periodo.strftime("%d/%m/%Y"),
                        "vendedor": a.empleado.nombre,
                        "productos": total_productos,
                        "valor_total": valor_total,
                    }
                )
            return resultado

    def deudas_por_cobrar(self, limite: int = 6) -> list[dict]:
        with SessionLocal() as session:
            deudas = (
                session.query(Deuda)
                .filter(Deuda.estado == EstadoDeuda.PENDIENTE)
                .order_by(Deuda.fecha)
                .limit(limite)
                .all()
            )
            hoy = date.today()
            return [
                {
                    "cliente": d.cliente.nombre,
                    "monto": d.precio_unitario * d.cantidad,
                    "ultimo_abono": d.fecha_pago.strftime("%d/%m/%Y") if d.fecha_pago else "-",
                    "dias": (hoy - d.fecha).days,
                }
                for d in deudas
            ]

    def actividad_vendedores(self) -> list[dict]:
        with SessionLocal() as session:
            hoy = date.today()
            inicio_mes = hoy.replace(day=1)

            vendedores = session.query(Empleado).filter(Empleado.activo.is_(True)).all()
            resultado = []
            for v in vendedores:
                detalles_mes = (
                    session.query(AsignacionDetalle)
                    .join(Asignacion)
                    .filter(Asignacion.empleado_id == v.id, Asignacion.periodo >= inicio_mes)
                    .all()
                )
                ventas = sum(d.cantidad_vendida * d.precio_unitario for d in detalles_mes)
                recibos = len(detalles_mes)

                recaudado = (
                    session.query(func.sum(Deuda.precio_unitario * Deuda.cantidad))
                    .filter(
                        Deuda.empleado_id == v.id,
                        Deuda.estado == EstadoDeuda.PAGADA,
                        Deuda.fecha_pago >= inicio_mes,
                    )
                    .scalar()
                    or 0
                )

                resultado.append(
                    {
                        "vendedor": v.nombre,
                        "ventas": ventas,
                        "recaudado": recaudado,
                        "recibos": recibos,
                    }
                )
            return resultado
