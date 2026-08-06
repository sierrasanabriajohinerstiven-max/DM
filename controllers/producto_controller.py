from sqlalchemy import func

from database.db import SessionLocal
from models.producto import Producto, UnidadMedida, Recipiente

STOCK_MINIMO_ALERTA = 15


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
                stock=stock,
                recipiente=Recipiente(recipiente),
                cantidad_medida=cantidad_medida,
                unidad_medida=UnidadMedida(unidad_medida),
            )
            session.add(producto)
            session.commit()
            return {"ok": True, "id": producto.id}

    def editar(
        self,
        producto_id: int,
        codigo: str,
        nombre: str,
        precio: float,
        stock: int,
        recipiente: str,
        cantidad_medida: float,
        unidad_medida: str,
    ) -> dict:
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
            producto.stock = stock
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
                .filter(Producto.stock < STOCK_MINIMO_ALERTA)
                .order_by(Producto.stock)
                .all()
            )

    def valor_total_inventario(self) -> float:
        with SessionLocal() as session:
            productos = session.query(Producto).all()
            return sum(p.precio * p.stock for p in productos)
