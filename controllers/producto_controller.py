from sqlalchemy import func

from database.db import SessionLocal
from models.producto import Producto, UnidadMedida, Recipiente
from models.movimiento_inventario import TipoMovimiento
from controllers.inventario_controller import registrar_movimiento

# Valor con el que arranca stock_minimo en los productos que no lo tengan fijado.
STOCK_MINIMO_POR_DEFECTO = 15


class ProductoController:
    def listar(self) -> list[Producto]:
        with SessionLocal() as session:
            return list(session.query(Producto).order_by(Producto.nombre).all())

    def _codigo_libre(self, session, codigo: str, producto_id: int | None = None) -> bool:
        consulta = session.query(Producto).filter(func.lower(Producto.codigo) == codigo.lower())
        if producto_id is not None:
            consulta = consulta.filter(Producto.id != producto_id)
        return consulta.first() is None

    def crear(
        self,
        codigo: str,
        nombre: str,
        precio: float,
        stock: int,
        recipiente: str,
        cantidad_medida: float,
        unidad_medida: str,
        stock_minimo: int = STOCK_MINIMO_POR_DEFECTO,
    ) -> dict:
        codigo = codigo.strip()
        if not codigo:
            return {"ok": False, "error": "El código del producto es obligatorio."}

        with SessionLocal() as session:
            if not self._codigo_libre(session, codigo):
                return {"ok": False, "error": f"Ya existe un producto con el código {codigo}."}

            producto = Producto(
                codigo=codigo,
                nombre=nombre,
                precio=precio,
                stock=0,  # entra por el libro de movimientos, no de una
                stock_minimo=max(0, int(stock_minimo)),
                recipiente=Recipiente(recipiente),
                cantidad_medida=cantidad_medida,
                unidad_medida=UnidadMedida(unidad_medida),
            )
            session.add(producto)
            session.flush()

            # El stock inicial tambien deja rastro: si entrara directo, la suma de
            # los movimientos ya no explicaria el stock desde el primer dia.
            if int(stock) > 0:
                registrar_movimiento(
                    session,
                    producto,
                    TipoMovimiento.PRODUCCION,
                    int(stock),
                    "Stock inicial al crear el producto",
                )

            session.commit()
            return {"ok": True, "id": producto.id}

    def editar(
        self,
        producto_id: int,
        codigo: str,
        nombre: str,
        precio: float,
        recipiente: str,
        cantidad_medida: float,
        unidad_medida: str,
        stock_minimo: int = STOCK_MINIMO_POR_DEFECTO,
    ) -> dict:
        """El stock no se edita aqui a proposito: se mueve con una produccion o un
        ajuste, para que siempre quede dicho de donde salio la diferencia."""
        codigo = codigo.strip()
        if not codigo:
            return {"ok": False, "error": "El código del producto es obligatorio."}

        with SessionLocal() as session:
            producto = session.get(Producto, producto_id)
            if producto is None:
                return {"ok": False, "error": "No se encontró el producto."}
            if not self._codigo_libre(session, codigo, producto_id):
                return {"ok": False, "error": f"Ya existe un producto con el código {codigo}."}

            producto.codigo = codigo
            producto.nombre = nombre
            producto.precio = precio
            producto.stock_minimo = max(0, int(stock_minimo))
            producto.recipiente = Recipiente(recipiente)
            producto.cantidad_medida = cantidad_medida
            producto.unidad_medida = UnidadMedida(unidad_medida)
            session.commit()
            return {"ok": True, "id": producto.id}

    def eliminar(self, producto_id: int) -> None:
        with SessionLocal() as session:
            producto = session.get(Producto, producto_id)
            if producto is not None:
                session.delete(producto)
                session.commit()

    def productos_bajo_stock(self) -> list[Producto]:
        with SessionLocal() as session:
            return list(
                session.query(Producto)
                .filter(Producto.stock < Producto.stock_minimo)
                .order_by(Producto.stock)
                .all()
            )

    def valor_total_inventario(self) -> float:
        with SessionLocal() as session:
            productos = session.query(Producto).all()
            return sum(p.precio * p.stock for p in productos)
