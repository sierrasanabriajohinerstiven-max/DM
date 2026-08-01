from database.db import SessionLocal
from models.producto import Producto, UnidadMedida

STOCK_MINIMO_ALERTA = 15


class ProductoController:
    def listar(self) -> list[Producto]:
        with SessionLocal() as session:
            return list(session.query(Producto).order_by(Producto.nombre).all())

    def crear(
        self, nombre: str, precio: float, stock: int, cantidad_medida: float, unidad_medida: str
    ) -> Producto:
        with SessionLocal() as session:
            producto = Producto(
                nombre=nombre,
                precio=precio,
                stock=stock,
                cantidad_medida=cantidad_medida,
                unidad_medida=UnidadMedida(unidad_medida),
            )
            session.add(producto)
            session.commit()
            session.refresh(producto)
            return producto

    def editar(
        self,
        producto_id: int,
        nombre: str,
        precio: float,
        stock: int,
        cantidad_medida: float,
        unidad_medida: str,
    ) -> Producto | None:
        with SessionLocal() as session:
            producto = session.get(Producto, producto_id)
            if producto is None:
                return None
            producto.nombre = nombre
            producto.precio = precio
            producto.stock = stock
            producto.cantidad_medida = cantidad_medida
            producto.unidad_medida = UnidadMedida(unidad_medida)
            session.commit()
            session.refresh(producto)
            return producto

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
                .filter(Producto.stock < STOCK_MINIMO_ALERTA)
                .order_by(Producto.stock)
                .all()
            )

    def valor_total_inventario(self) -> float:
        with SessionLocal() as session:
            productos = session.query(Producto).all()
            return sum(p.precio * p.stock for p in productos)
