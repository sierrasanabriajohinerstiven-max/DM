from datetime import date, datetime

from sqlalchemy.orm import joinedload

from database.db import SessionLocal
from models.asignacion import Asignacion
from models.asignacion_detalle import AsignacionDetalle
from models.producto import Producto


def _periodo_actual() -> date:
    return date.today().replace(day=1)


class AsignacionController:
    def resumen_por_empleado(self) -> dict[int, dict]:
        """Totales de mercancia asignada por empleado en el periodo actual (para las tarjetas)."""
        with SessionLocal() as session:
            asignaciones = (
                session.query(Asignacion)
                .options(joinedload(Asignacion.detalles).joinedload(AsignacionDetalle.producto))
                .filter(Asignacion.periodo == _periodo_actual())
                .all()
            )
            resumen = {}
            for a in asignaciones:
                detalles = [d for d in a.detalles if d.cantidad_nueva > 0]
                if not detalles:
                    continue
                resumen[a.empleado_id] = {
                    "productos": len(detalles),
                    "total_unidades": sum(d.cantidad_nueva for d in detalles),
                    "total_valor": sum(d.cantidad_nueva * d.producto.precio for d in detalles),
                    "fecha_limite": a.fecha_limite.isoformat() if a.fecha_limite else None,
                }
            return resumen

    def obtener_asignacion(self, empleado_id: int) -> dict:
        with SessionLocal() as session:
            asignacion = (
                session.query(Asignacion)
                .options(joinedload(Asignacion.detalles).joinedload(AsignacionDetalle.producto))
                .filter(Asignacion.empleado_id == empleado_id, Asignacion.periodo == _periodo_actual())
                .first()
            )
            if asignacion is None:
                return {"fecha_limite": None, "detalles": []}
            return {
                "fecha_limite": asignacion.fecha_limite.isoformat() if asignacion.fecha_limite else None,
                "detalles": [
                    {
                        "detalle_id": d.id,
                        "producto_id": d.producto_id,
                        "nombre": d.producto.nombre,
                        "precio": d.producto.precio,
                        "cantidad": d.cantidad_nueva,
                    }
                    for d in asignacion.detalles
                    if d.cantidad_nueva > 0
                ],
            }

    def _obtener_o_crear_asignacion(self, session, empleado_id: int) -> Asignacion:
        periodo = _periodo_actual()
        asignacion = (
            session.query(Asignacion)
            .filter(Asignacion.empleado_id == empleado_id, Asignacion.periodo == periodo)
            .first()
        )
        if asignacion is None:
            asignacion = Asignacion(empleado_id=empleado_id, periodo=periodo, fecha_creacion=datetime.now())
            session.add(asignacion)
            session.flush()
        return asignacion

    def guardar_lista(self, empleado_id: int, fecha_limite: str | None, items: list[dict]) -> dict:
        """Aplica de una sola vez la lista completa {producto_id, cantidad} armada en el borrador."""
        if not items:
            return {"ok": False, "error": "La lista está vacía."}

        cantidades_por_producto: dict[int, int] = {}
        for item in items:
            cantidad = int(item["cantidad"])
            if cantidad <= 0:
                return {"ok": False, "error": "Hay cantidades inválidas en la lista."}
            producto_id = int(item["producto_id"])
            cantidades_por_producto[producto_id] = cantidades_por_producto.get(producto_id, 0) + cantidad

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
            asignacion.fecha_limite = date.fromisoformat(fecha_limite) if fecha_limite else None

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

                producto.stock -= cantidad
                detalle.cantidad_nueva += cantidad

            session.commit()
            return {"ok": True}

    def exportar_excel(self, empleado_id: int, ruta: str) -> dict:
        from openpyxl import Workbook
        from openpyxl.styles import Font

        with SessionLocal() as session:
            asignacion = (
                session.query(Asignacion)
                .options(
                    joinedload(Asignacion.detalles).joinedload(AsignacionDetalle.producto),
                    joinedload(Asignacion.empleado),
                )
                .filter(Asignacion.empleado_id == empleado_id, Asignacion.periodo == _periodo_actual())
                .first()
            )
            if asignacion is None:
                return {"ok": False, "error": "No hay mercancía asignada para este vendedor."}

            detalles = [d for d in asignacion.detalles if d.cantidad_nueva > 0]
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
                subtotal = d.cantidad_nueva * d.producto.precio
                total_unidades += d.cantidad_nueva
                total_valor += subtotal
                ws.append([d.producto.nombre, d.cantidad_nueva, d.producto.precio, subtotal])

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

    def eliminar_detalle(self, detalle_id: int) -> None:
        with SessionLocal() as session:
            detalle = session.get(AsignacionDetalle, detalle_id)
            if detalle is None:
                return
            producto = session.get(Producto, detalle.producto_id)
            if producto is not None:
                producto.stock += detalle.cantidad_nueva
            session.delete(detalle)
            session.commit()
