from sqlalchemy.orm import joinedload

from database.db import SessionLocal
from models.deuda import Deuda, EstadoDeuda


class DeudaController:
    def listar_deudores(self) -> list[dict]:
        """Clientes con al menos una deuda pendiente, con el monto total adeudado."""
        with SessionLocal() as session:
            deudas = (
                session.query(Deuda)
                .options(joinedload(Deuda.cliente))
                .filter(Deuda.estado == EstadoDeuda.PENDIENTE)
                .all()
            )

            por_cliente: dict[int, dict] = {}
            for d in deudas:
                info = por_cliente.setdefault(
                    d.cliente_id,
                    {
                        "id": d.cliente.id,
                        "nombre": d.cliente.nombre,
                        "telefono": d.cliente.telefono,
                        "identificacion": d.cliente.identificacion,
                        "monto": 0.0,
                    },
                )
                info["monto"] += d.cantidad * d.precio_unitario

            return sorted(por_cliente.values(), key=lambda c: c["nombre"])

    def listar_deudas_por_cliente(self, cliente_id: int) -> list[dict]:
        """Deudas pendientes de un cliente, agrupadas por venta (cada venta = una deuda separada)."""
        with SessionLocal() as session:
            deudas = (
                session.query(Deuda)
                .options(joinedload(Deuda.empleado), joinedload(Deuda.producto))
                .filter(Deuda.cliente_id == cliente_id, Deuda.estado == EstadoDeuda.PENDIENTE)
                .order_by(Deuda.fecha)
                .all()
            )

            grupos: dict[str, dict] = {}
            for d in deudas:
                clave = f"venta-{d.venta_id}" if d.venta_id is not None else f"deuda-{d.id}"
                grupo = grupos.setdefault(
                    clave,
                    {
                        "id": clave,
                        "fecha": d.fecha.strftime("%d/%m/%Y"),
                        "vendedor": d.empleado.nombre,
                        "monto": 0.0,
                        "productos": [],
                    },
                )
                subtotal = d.cantidad * d.precio_unitario
                grupo["monto"] += subtotal
                grupo["productos"].append(
                    {
                        "nombre": d.producto.nombre,
                        "cantidad": d.cantidad,
                        "precio": d.precio_unitario,
                        "subtotal": subtotal,
                    }
                )

            return sorted(grupos.values(), key=lambda g: g["fecha"])
