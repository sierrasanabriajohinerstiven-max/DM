from sqlalchemy import func

from database.db import SessionLocal
from models.categoria import Categoria
from models.producto import Producto


class CategoriaController:
    def listar(self) -> list[dict]:
        with SessionLocal() as session:
            categorias = session.query(Categoria).order_by(Categoria.nombre).all()
            return [{"id": c.id, "nombre": c.nombre} for c in categorias]

    def crear(self, nombre: str) -> dict:
        nombre = nombre.strip()
        if not nombre:
            return {"ok": False, "error": "El nombre de la categoría es obligatorio."}

        with SessionLocal() as session:
            existe = (
                session.query(Categoria)
                .filter(func.lower(Categoria.nombre) == nombre.lower())
                .first()
            )
            if existe:
                return {"ok": False, "error": f"Ya existe la categoría {existe.nombre}."}

            categoria = Categoria(nombre=nombre)
            session.add(categoria)
            session.commit()
            return {"ok": True, "id": categoria.id, "nombre": categoria.nombre}

    def eliminar(self, categoria_id: int) -> dict:
        with SessionLocal() as session:
            en_uso = (
                session.query(Producto).filter(Producto.categoria_id == categoria_id).first()
            )
            if en_uso:
                return {
                    "ok": False,
                    "error": "No se puede borrar: hay productos que todavía usan esta categoría.",
                }

            categoria = session.get(Categoria, categoria_id)
            if categoria is not None:
                session.delete(categoria)
                session.commit()
            return {"ok": True}
