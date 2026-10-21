"""Volumen: las consultas habituales siguen siendo rapidas con anos de historial.

    venv\\Scripts\\python tests\\rendimiento.py

Los datos son sinteticos y viven en una base temporal. Se evitan los limites de
tiempo ajustados (dependen de la maquina): se comprueban los PLANES de consulta
(que usen un indice, que es determinista) y un tiempo con mucho margen para lo que
antes tardaba decenas de segundos.
"""
from __future__ import annotations

import random
import sqlite3
import time
from datetime import datetime, timedelta

import _arnes as arnes
from _arnes import arrancar_base, revisar


def _db() -> str:
    from config import DB_PATH
    return str(DB_PATH)


# ============================================================ R1
def escenario_r1():
    """Las consultas por cliente, venta y producto usan un indice (base nueva)."""
    arrancar_base()
    con = sqlite3.connect(_db())
    consultas = {
        "ventas de un cliente": "SELECT * FROM ventas WHERE cliente_id = 5",
        "ventas de un dia": "SELECT * FROM ventas WHERE fecha >= '2026-01-01' AND fecha < '2026-01-02'",
        "lineas de una venta": "SELECT * FROM venta_detalle WHERE venta_id = 5",
        "deudas pendientes de un cliente": "SELECT * FROM deudas WHERE cliente_id = 5 AND estado = 'PENDIENTE'",
        "deudas de una venta": "SELECT * FROM deudas WHERE venta_id = 5",
        "libro de un producto": "SELECT * FROM movimientos_inventario WHERE producto_id = 5",
        "abonos de un cliente": "SELECT * FROM abonos_cliente WHERE cliente_id = 5",
        "abonos de un periodo": "SELECT * FROM abonos_cliente WHERE fecha >= '2026-01-01'",
        "recibo de una venta": "SELECT * FROM recibos WHERE venta_id = 5",
    }
    for nombre, sql in consultas.items():
        plan = " | ".join(f[3] for f in con.execute("EXPLAIN QUERY PLAN " + sql))
        revisar("USING INDEX" in plan or "USING COVERING INDEX" in plan, f"{nombre}: usa un indice ({plan})")
    con.close()


# ============================================================ R2
def escenario_r2():
    """Una base migrada desde una version anterior tambien recibe los indices."""
    from migraciones import _base_legacy

    _base_legacy()
    from database.db import _INDICES, init_db

    init_db()
    con = sqlite3.connect(_db())
    existentes = {f[0] for f in con.execute("SELECT name FROM sqlite_master WHERE type='index'")}
    con.close()
    faltan = [n for n, _, _ in _INDICES if n not in existentes]
    revisar(not faltan, f"todos los indices existen tras migrar una base vieja (faltan {faltan})")


# ============================================================ R3
def escenario_r3():
    """El cuadre de inventario es correcto y rapido con miles de productos y movimientos."""
    arrancar_base()
    random.seed(11)
    n_prod, por_producto = 5000, 20
    con = sqlite3.connect(_db())
    cur = con.cursor()
    cur.executemany(
        "INSERT INTO productos (codigo, nombre, precio, stock, stock_minimo, unidad_base) VALUES (?,?,?,?,?,?)",
        [(f"{i:06d}", f"Producto {i}", 1000, 0.0, 1.0, "unidad") for i in range(1, n_prod + 1)])
    ahora = datetime.now()
    movimientos, stock, desajustados = [], {}, set()
    for pid in range(1, n_prod + 1):
        total = 0.0
        for k in range(por_producto):
            c = float(random.randint(1, 50)) if k == 0 else float(random.choice([-1, 1]) * random.randint(1, 3))
            total += c
            movimientos.append((pid, "AJUSTE", c, total, (ahora - timedelta(minutes=k)).isoformat(sep=" "), "x"))
        stock[pid] = total
    # 7 productos con el stock tocado "por fuera del libro"
    for pid in random.sample(range(1, n_prod + 1), 7):
        stock[pid] += 5
        desajustados.add(pid)
    cur.executemany(
        "INSERT INTO movimientos_inventario (producto_id,tipo,cantidad,stock_resultante,fecha,motivo) VALUES (?,?,?,?,?,?)",
        movimientos)
    cur.executemany("UPDATE productos SET stock = ? WHERE id = ?", [(s, p) for p, s in stock.items()])
    con.commit()
    con.close()

    from controllers.inventario_controller import InventarioController

    t0 = time.time()
    resultado = InventarioController().verificar_cuadre()
    segundos = time.time() - t0
    nombres = {f"Producto {p}" for p in desajustados}
    revisar({r["producto"] for r in resultado} == nombres,
            f"detecta exactamente los 7 productos descuadrados (detecto {len(resultado)})")
    revisar(all(abs(r["diferencia"] - 5) < 1e-6 for r in resultado), "y la diferencia de cada uno es la real (5)")
    revisar(segundos < 10, f"con {n_prod} productos y {n_prod * por_producto} movimientos tarda poco ({segundos:.2f} s; antes ~40 s)")


ESCENARIOS = {
    "r1": ("R1  Consultas habituales con indice", escenario_r1),
    "r2": ("R2  Indices tambien en bases migradas", escenario_r2),
    "r3": ("R3  Cuadre con miles de productos", escenario_r3),
}

if __name__ == "__main__":
    arnes.ejecutar(__file__, ESCENARIOS, "RENDIMIENTO - volumen de datos")
