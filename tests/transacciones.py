"""Fallos a mitad de una operacion: lo confirmado se conserva y lo que no, no
deja rastro.

    venv\\Scripts\\python tests\\transacciones.py

Se inyectan errores (una excepcion en medio de una venta, un commit que falla
como si el disco estuviera lleno, el historial caido) y se comprueba la base
completa antes y despues.
"""
from __future__ import annotations

import os
from contextlib import contextmanager

import _arnes as arnes
from _arnes import arrancar_base, revisar


def _preparar():
    arrancar_base()
    from controllers.cliente_controller import ClienteController
    from controllers.deuda_controller import DeudaController
    from controllers.producto_controller import ProductoController
    from controllers.venta_controller import VentaController

    pc, cc = ProductoController(), ClienteController()
    pc.crear("A", "Arroz", 3800, 100, "libra", 10, None, None, [])
    pc.crear("B", "Frijol", 5000, 100, "libra", 10, None, None, [])
    productos = {p["codigo"]: p["id"] for p in pc.listar_dict()}
    cli = cc.crear({"nombre": "Cliente", "telefono": "3000000000"})["id"]
    return {"vc": VentaController(), "dc": DeudaController(), "pa": productos["A"],
            "pb": productos["B"], "cli": cli}


def _foto() -> dict:
    """Todo lo que una operacion fallida no puede haber cambiado."""
    from database.db import SessionLocal
    from models.abono_cliente import AbonoCliente
    from models.consecutivo import Consecutivo
    from models.deuda import Deuda
    from models.historial import HistorialAccion
    from models.movimiento_inventario import MovimientoInventario
    from models.producto import Producto
    from models.recibo import Recibo
    from models.venta import Venta, VentaDetalle

    with SessionLocal() as s:
        return {
            "stock": [(p.id, p.stock) for p in s.query(Producto).order_by(Producto.id)],
            "ventas": s.query(Venta).count(),
            "detalles": s.query(VentaDetalle).count(),
            "deudas": [(d.id, d.monto_pagado, d.estado.value) for d in s.query(Deuda).order_by(Deuda.id)],
            "movs": s.query(MovimientoInventario).count(),
            "recibos": s.query(Recibo).count(),
            "abonos": s.query(AbonoCliente).count(),
            "historial": s.query(HistorialAccion).count(),
            "contadores": [(c.nombre, c.valor) for c in s.query(Consecutivo).order_by(Consecutivo.nombre)],
        }


def _items(c):
    return [
        {"producto_id": c["pa"], "cantidad": 2, "precio_unitario": 3800, "factor_presentacion": 1},
        {"producto_id": c["pb"], "cantidad": 3, "precio_unitario": 5000, "factor_presentacion": 1},
    ]


@contextmanager
def _commit_que_falla():
    """Hace que el siguiente commit de CUALQUIER sesion falle, como un disco
    lleno o un archivo bloqueado."""
    from sqlalchemy import event
    from sqlalchemy.exc import OperationalError
    from sqlalchemy.orm import Session

    def _fallar(session):
        raise OperationalError("COMMIT", {}, Exception("disk I/O error"))

    event.listen(Session, "before_commit", _fallar)
    try:
        yield
    finally:
        event.remove(Session, "before_commit", _fallar)


# ============================================================ T1
def escenario_t1():
    """Una excepcion en la 2.a linea de una venta no deja la 1.a a medias."""
    c = _preparar()
    import controllers.venta_controller as vcm

    antes = _foto()
    original = vcm.registrar_movimiento
    llamadas = {"n": 0}

    def _explota_en_la_segunda(*a, **k):
        llamadas["n"] += 1
        if llamadas["n"] == 2:
            raise RuntimeError("fallo inyectado en la segunda linea")
        return original(*a, **k)

    vcm.registrar_movimiento = _explota_en_la_segunda
    try:
        try:
            c["vc"].crear_venta_directa(c["cli"], 0, 0, _items(c))
            revisar(False, "la venta debia fallar")
        except RuntimeError:
            revisar(True, "la excepcion llega a quien llamo (la interfaz la muestra)")
    finally:
        vcm.registrar_movimiento = original

    revisar(_foto() == antes, "no queda stock, venta, deuda, recibo ni contador a medias")
    ok = c["vc"].crear_venta_directa(c["cli"], 0, 0, _items(c))
    revisar(ok.get("ok") and ok["consecutivo"] == 1,
            f"la siguiente venta sale con el consecutivo 1, sin hueco (fue {ok.get('consecutivo')})")


# ============================================================ T2
def escenario_t2():
    """El commit falla (disco lleno): nada queda guardado y todo sigue sirviendo."""
    c = _preparar()
    antes = _foto()

    with _commit_que_falla():
        try:
            r = c["vc"].crear_venta_directa(c["cli"], 0, 0, _items(c))
            revisar(not (isinstance(r, dict) and r.get("ok")), "la venta no se da por buena")
        except Exception as e:  # noqa: BLE001
            revisar(True, f"el fallo del commit sale como excepcion ({type(e).__name__})")
    revisar(_foto() == antes, "tras el commit fallido la base esta intacta")

    # Con una deuda real, un abono cuyo commit falla no puede dejar la deuda tocada.
    ok = c["vc"].crear_venta_directa(c["cli"], 0, 0, _items(c))
    revisar(ok.get("ok"), "una venta normal a credito sigue funcionando despues")
    grupo = c["dc"].listar_deudas_por_cliente(c["cli"])[0]
    antes = _foto()
    with _commit_que_falla():
        try:
            c["dc"].registrar_abono(c["cli"], grupo["id"], 5000)
        except Exception:  # noqa: BLE001
            pass
    revisar(_foto() == antes, "un abono con commit fallido no toca la deuda ni crea el abono")
    ok = c["dc"].registrar_abono(c["cli"], grupo["id"], 5000)
    revisar(ok.get("ok"), "y el abono se puede volver a intentar")


# ============================================================ T3
def escenario_t3():
    """Si el historial falla DESPUES de confirmar, la operacion sigue siendo buena.

    El historial es una bitacora: si su escritura falla, la venta ya esta
    guardada. Mostrar un error haria que la persona la repita y la duplique."""
    c = _preparar()
    import controllers.historial_controller as hc

    original = hc.SessionLocal

    def _historial_caido(*a, **k):
        raise OSError("historial no disponible (inyectado)")

    hc.SessionLocal = _historial_caido
    try:
        try:
            r = c["vc"].crear_venta_directa(c["cli"], 0, 0, _items(c))
        except Exception as e:  # noqa: BLE001
            r = {"ok": False, "excepcion": type(e).__name__}
        revisar(r.get("ok") is True,
                f"la venta se informa como hecha aunque el historial falle ({r})")
        antes = _foto()
        grupo = c["dc"].listar_deudas_por_cliente(c["cli"])[0]
        try:
            a = c["dc"].registrar_abono(c["cli"], grupo["id"], 1000)
        except Exception as e:  # noqa: BLE001
            a = {"ok": False, "excepcion": type(e).__name__}
        revisar(a.get("ok") is True, f"el abono se informa como hecho aunque el historial falle ({a})")
        revisar(_foto()["abonos"] == antes["abonos"] + 1, "y el abono quedo guardado una sola vez")
    finally:
        hc.SessionLocal = original


# ============================================================ T4
def escenario_t4():
    """Otro programa tiene la base bloqueada: la operacion falla con claridad y sin dejar nada."""
    c = _preparar()
    import sqlite3
    import time

    from config import DB_PATH

    antes = _foto()
    bloqueo = sqlite3.connect(DB_PATH, timeout=0.1)
    bloqueo.execute("BEGIN EXCLUSIVE")
    try:
        t0 = time.time()
        try:
            c["vc"].crear_venta_directa(c["cli"], 0, 0, _items(c))
            revisar(False, "con la base bloqueada la venta debia fallar")
        except Exception as e:  # noqa: BLE001
            revisar("locked" in str(e).lower(), f"el error dice que la base esta bloqueada ({type(e).__name__})")
        espera = time.time() - t0
        revisar(espera < 30, f"no se queda esperando para siempre ({espera:.1f} s)")
    finally:
        bloqueo.rollback()
        bloqueo.close()
    revisar(_foto() == antes, "no queda nada guardado")
    ok = c["vc"].crear_venta_directa(c["cli"], 0, 0, _items(c))
    revisar(ok.get("ok") and ok["consecutivo"] == 1, f"al soltarse el bloqueo la venta funciona y sale la numero 1 ({ok.get('consecutivo')})")


# ============================================================ T5
def escenario_t5():
    """El programa se cierra de golpe a mitad de una venta: la base queda sana y sin la venta."""
    c = _preparar()
    import subprocess
    import sys

    codigo = '''
import os, sys
sys.path.insert(0, {raiz!r})
from database.db import init_db
init_db()
import controllers.venta_controller as m
from controllers.venta_controller import VentaController
real = m.registrar_movimiento
n = {{"i": 0}}
def corte(*a, **k):
    n["i"] += 1
    if n["i"] == 2:
        os._exit(3)          # como un corte de luz o un cierre forzado
    return real(*a, **k)
m.registrar_movimiento = corte
VentaController().crear_venta_directa({cli}, 0, 0, {items!r})
'''.format(raiz=str(arnes.RAIZ), cli=c["cli"], items=_items(c))
    r = subprocess.run([sys.executable, "-c", codigo], env=dict(os.environ), capture_output=True, text=True)
    revisar(r.returncode == 3, f"el proceso se corto a la fuerza a mitad de la venta (codigo {r.returncode})")

    from database.db import verificar_integridad

    revisar(verificar_integridad() == {"integridad": [], "referencias_rotas": []}, "la base pasa integrity_check y sin referencias rotas")
    f = _foto()
    revisar(f["ventas"] == 0 and f["detalles"] == 0 and f["movs"] == 2 and f["recibos"] == 0 and f["deudas"] == [],
            f"no quedo ninguna venta a medias (ventas {f['ventas']}, lineas {f['detalles']}, recibos {f['recibos']})")
    revisar(all(s == 100 for _, s in f["stock"]), f"el stock no se movio ({f['stock']})")
    ok = c["vc"].crear_venta_directa(c["cli"], 0, 0, _items(c))
    revisar(ok.get("ok") and ok["consecutivo"] == 1, f"al volver a abrir, la siguiente venta es la numero 1 ({ok.get('consecutivo')})")


ESCENARIOS = {
    "t1": ("T1  Excepcion a mitad de una venta", escenario_t1),
    "t2": ("T2  Commit fallido (disco lleno)", escenario_t2),
    "t3": ("T3  Historial caido tras confirmar", escenario_t3),
    "t4": ("T4  Base bloqueada por otro programa", escenario_t4),
    "t5": ("T5  Cierre de golpe a mitad de una venta", escenario_t5),
}

if __name__ == "__main__":
    arnes.ejecutar(__file__, ESCENARIOS, "TRANSACCIONES - fallos a mitad de una operacion")
