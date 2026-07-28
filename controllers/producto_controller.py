from database.db import SessionLocal
from models.producto import Producto


class ProductoController:
    def listar(self) -> list[Producto]:
        with SessionLocal() as session:
            return list(session.query(Producto).order_by(Producto.nombre).all())

    def crear(
        self, nombre: str, precio: float, stock: int, peso_neto_gramos: float, stock_minimo: int = 10
    ) -> Producto:
        with SessionLocal() as session:
            producto = Producto(
                nombre=nombre,
                precio=precio,
                stock=stock,
                peso_neto_gramos=peso_neto_gramos,
                stock_minimo=stock_minimo,
            )
            session.add(producto)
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
                .filter(Producto.stock <= Producto.stock_minimo)
                .order_by(Producto.stock)
                .all()
            )

    def valor_total_inventario(self) -> float:
        with SessionLocal() as session:
            productos = session.query(Producto).all()
            return sum(p.precio * p.stock for p in productos)
