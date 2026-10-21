"""Inventario inicial (semilla): se siembra una sola vez, completo o nada, y con datos validos.

    venv\\Scripts\\python tests\\semilla.py
"""
from __future__ import annotations

import _arnes as arnes
from _arnes import arrancar_base, revisar


def _productos() -> int:
    from database.db import SessionLocal
    from models.producto import Producto

    with SessionLocal() as s:
        return s.query(Producto).count()


# ============================================================ S1
def escenario_s1():
    """Primera instalacion: se siembra una vez y no se duplica."""
    arrancar_base()
    from controllers.inventario_controller import InventarioController
    from controllers.inventario_semilla import asegurar_inventario_semilla

    creados = asegurar_inventario_semilla()
    revisar(creados > 100 and _productos() == creados, f"se siembran los productos ({creados})")
    revisar(asegurar_inventario_semilla() == 0 and _productos() == creados,
            "sembrar de nuevo no duplica ni cambia nada")
    revisar(InventarioController().verificar_cuadre() == [], "el stock sembrado cuadra con sus movimientos")


# ============================================================ S2
def escenario_s2():
    """Una base que ya tiene productos propios no se toca."""
    arrancar_base()
    from controllers.inventario_semilla import asegurar_inventario_semilla
    from controllers.producto_controller import ProductoController

    ProductoController().crear("MIO", "Mi producto", 1234, 7, "unidad", 2, None, None, [])
    revisar(asegurar_inventario_semilla() == 0, "con un producto propio no se siembra nada")
    p = ProductoController().listar_dict()
    revisar(len(p) == 1 and p[0]["nombre"] == "Mi producto" and p[0]["precio"] == 1234 and p[0]["stock"] == 7,
            "y el producto propio queda tal cual")


# ============================================================ S3
def escenario_s3():
    """Si la siembra falla a mitad no queda nada a medias, y se puede volver a intentar."""
    arrancar_base()
    import controllers.inventario_semilla as semilla

    real = semilla._precio_por_mayor
    llamadas = {"n": 0}

    def _explota(*a, **k):
        llamadas["n"] += 1
        if llamadas["n"] == 300:
            raise RuntimeError("fallo inyectado a mitad de la siembra")
        return real(*a, **k)

    semilla._precio_por_mayor = _explota
    try:
        try:
            semilla.asegurar_inventario_semilla()
            revisar(False, "la siembra debia fallar")
        except RuntimeError:
            revisar(True, "el fallo se propaga (el arranque lo registra)")
    finally:
        semilla._precio_por_mayor = real

    from database.db import SessionLocal
    from models.categoria import Categoria
    from models.movimiento_inventario import MovimientoInventario

    with SessionLocal() as s:
        revisar(_productos() == 0 and s.query(Categoria).count() == 0 and s.query(MovimientoInventario).count() == 0,
                "no queda ni un producto, categoria ni movimiento a medias")
    revisar(semilla.asegurar_inventario_semilla() > 100, "y al reintentar se siembra completo")


# ============================================================ S4
def escenario_s4():
    """Tras 'Borrar todos los datos' la aplicacion queda vacia: no se vuelve a sembrar."""
    from controllers.arranque import preparar_datos

    preparar_datos()                                   # primer arranque: siembra
    n = _productos()
    revisar(n > 100, f"el primer arranque siembra el catalogo ({n})")

    import os
    from controllers.backup_controller import BackupController

    destino = os.path.join(os.environ["DM_DATA_DIR"], "antes_de_borrar.db")
    r = BackupController().borrar_todo(destino)
    revisar(r.get("ok"), f"se borra todo ({r.get('error', '')})")
    revisar(_productos() == 0, "la base queda sin productos")

    preparar_datos()                                   # el siguiente arranque
    revisar(_productos() == 0, f"el siguiente arranque NO vuelve a sembrar el catalogo ({_productos()} productos)")


# ============================================================ S5
def escenario_s5():
    """Calidad de los datos sembrados."""
    arrancar_base()
    from controllers.inventario_semilla import asegurar_inventario_semilla
    from database.db import SessionLocal
    from models.presentacion_producto import PresentacionProducto
    from models.producto import Producto

    asegurar_inventario_semilla()
    with SessionLocal() as s:
        productos = s.query(Producto).all()
        precios_malos = [p.nombre for p in productos if not (p.precio > 0)]
        stock_malo = [p.nombre for p in productos if p.stock < 0 or p.stock_minimo < 0]
        codigos = [p.codigo for p in productos]
        sin_categoria = [p.nombre for p in productos if p.categoria_id is None]
        nombres = [p.nombre.strip().lower() for p in productos]
        repetidos = sorted({n for n in nombres if nombres.count(n) > 1})
        revisar(not precios_malos, f"todo producto tiene precio > 0 ({precios_malos[:3]})")
        revisar(not stock_malo, f"ningun stock ni minimo negativo ({stock_malo[:3]})")
        revisar(len(set(codigos)) == len(codigos) and all(len(c) == 5 and c.isdigit() for c in codigos),
                "los codigos son unicos y de 5 cifras")
        revisar(not sin_categoria, f"todo producto tiene categoria ({sin_categoria[:3]})")
        revisar(not repetidos, f"no hay nombres de producto repetidos ({len(repetidos)}: {repetidos[:3]})")

        por_id = {p.id: p for p in productos}
        malas = []
        for pr in s.query(PresentacionProducto).all():
            unitario = por_id[pr.producto_id].precio
            if not (pr.factor > 0 and pr.precio > 0):
                malas.append((por_id[pr.producto_id].nombre, pr.nombre, "factor o precio no positivo"))
            elif pr.precio > pr.factor * unitario + 0.5:
                malas.append((por_id[pr.producto_id].nombre, pr.nombre, "cuesta mas que comprar las unidades sueltas"))
        revisar(not malas, f"presentaciones con factor y precio validos y sin recargo ({len(malas)}: {malas[:2]})")


ESCENARIOS = {
    "s1": ("S1  Primera siembra y sin duplicados", escenario_s1),
    "s2": ("S2  Una base con productos no se toca", escenario_s2),
    "s3": ("S3  Siembra interrumpida: todo o nada", escenario_s3),
    "s4": ("S4  Borrar todo no vuelve a sembrar", escenario_s4),
    "s5": ("S5  Calidad de los datos sembrados", escenario_s5),
}

if __name__ == "__main__":
    arnes.ejecutar(__file__, ESCENARIOS, "SEMILLA - inventario inicial")
