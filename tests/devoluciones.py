"""Devoluciones y anulaciones de ventas.

    venv\\Scripts\\python tests\\devoluciones.py

REGLAS (criterio conservador; el codigo anterior no traia ninguna politica):
  1. Una factura emitida NUNCA se borra ni se modifica, y su consecutivo no se
     reutiliza. Devolver crea un documento aparte (una devolucion) con su propio
     numero de la serie unica de recibos.
  2. Solo se devuelve lo que se vendio: por linea, cantidad <= vendida - ya devuelta.
  3. El valor devuelto es cantidad x el PRECIO DE LA FACTURA (no el precio de hoy).
  4. Ese valor se aplica PRIMERO a lo que el cliente todavia debe de esa factura
     (baja su deuda); lo que sobre es un REEMBOLSO: dinero que hay que devolverle.
     La aplicacion lo registra pero no mueve la caja sola.
  5. La mercancia vuelve al inventario con un movimiento de tipo devolucion,
     salvo que se indique que llego danada (reingresa_stock=False).
  6. Anular es devolver todo lo que quede por devolver.
  7. Todo ocurre en una sola transaccion y queda en el historial.
  8. El dashboard sigue mostrando lo facturado tal cual y muestra aparte lo devuelto;
     lo recaudado descuenta los reembolsos.
"""
from __future__ import annotations

import _arnes as arnes
from _arnes import arrancar_base, casi, revisar


def _preparar():
    arrancar_base()
    from controllers.cliente_controller import ClienteController
    from controllers.dashboard_controller import DashboardController
    from controllers.deuda_controller import DeudaController
    from controllers.devolucion_controller import DevolucionController
    from controllers.inventario_controller import InventarioController
    from controllers.producto_controller import ProductoController
    from controllers.recibo_controller import ReciboController
    from controllers.venta_controller import VentaController

    pc, cc = ProductoController(), ClienteController()
    pc.crear("A", "Arroz", 1000, 100, "unidad", 1, None, None, [])
    pc.crear("G", "Gaseosa", 1300, 100, "unidad", 1, None, None,
             [{"nombre": "Canastilla", "factor": 24, "precio": 28800, "es_predeterminada": False}])
    prods = {p["codigo"]: p for p in pc.listar_dict()}
    cli = cc.crear({"nombre": "Ana", "telefono": "300"})["id"]
    return {"dv": DevolucionController(), "vc": VentaController(), "dc": DeudaController(),
            "rc": ReciboController(), "ic": InventarioController(), "dash": DashboardController(),
            "pc": pc, "cli": cli, "A": prods["A"], "G": prods["G"]}


def _item(prod, cantidad, precio, factor=1, pres=None):
    d = {"producto_id": prod["id"], "cantidad": cantidad, "precio_unitario": precio, "factor_presentacion": factor}
    if pres:
        d.update({"presentacion_id": pres["id"], "presentacion_nombre": pres["nombre"]})
    return d


def _stock(c, cod) -> float:
    return next(p["stock"] for p in c["pc"].listar_dict() if p["codigo"] == cod)


def _lineas(c, venta_id):
    return c["dv"].disponible(venta_id)["lineas"]


def _foto():
    from database.db import SessionLocal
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
            "ventas": s.query(Venta).count(), "detalles": s.query(VentaDetalle).count(),
            "deudas": [(d.id, d.monto_pagado, d.estado.value, getattr(d, "monto_devuelto", 0)) for d in s.query(Deuda).order_by(Deuda.id)],
            "movs": s.query(MovimientoInventario).count(), "recibos": s.query(Recibo).count(),
            "historial": s.query(HistorialAccion).count(),
            "contadores": [(k.nombre, k.valor) for k in s.query(Consecutivo).order_by(Consecutivo.nombre)],
        }


# ============================================================ D2
def escenario_d2():
    """Anular una venta: todo vuelve, y no se puede anular dos veces."""
    c = _preparar()
    v = c["vc"].crear_venta_directa(c["cli"], 10000, 0, [_item(c["A"], 6, 1000), _item(c["G"], 4, 1000)])
    r = c["dv"].anular(v["venta_id"], "se facturo mal")
    revisar(r.get("ok") and r["tipo"] == "total", f"se anula ({r.get('error', '')})")
    revisar(casi(r["valor"], 10000) and casi(r["reembolso"], 10000), "valor y reembolso = total de la venta")
    revisar(_stock(c, "A") == 100 and _stock(c, "G") == 100, "el inventario vuelve exactamente a como estaba")
    revisar(c["dv"].disponible(v["venta_id"])["estado"] == "anulada", "la venta figura como anulada")
    antes = _foto()
    r2 = c["dv"].anular(v["venta_id"], "otra vez")
    revisar(r2.get("ok") is False and "anulada" in r2.get("error", "").lower(), f"anular de nuevo se rechaza ({r2.get('error')})")
    ln = _lineas(c, v["venta_id"])[0]
    r3 = c["dv"].devolver(v["venta_id"], [{"venta_detalle_id": ln["venta_detalle_id"], "cantidad": 1}], "x")
    revisar(r3.get("ok") is False, "devolver algo de una venta ya anulada se rechaza")
    revisar(_foto() == antes, "y los rechazos no cambian nada")
    revisar(c["ic"].verificar_cuadre() == [], "cuadre de inventario limpio")
    revisar(c["vc"].datos_factura(v["venta_id"])["ok"], "la factura original se sigue pudiendo reimprimir")


# ============================================================ D5
def escenario_d5():
    """Un cliente bloqueado por mora se desbloquea si anula la factura vencida."""
    from datetime import date, timedelta

    c = _preparar()
    v = c["vc"].crear_venta_directa(c["cli"], 0, 0, [_item(c["A"], 5, 1000)],
                                    fecha_iso=(date.today() - timedelta(days=20)).isoformat())
    from database.db import SessionLocal
    from models.deuda import Deuda
    with SessionLocal() as s:
        for d in s.query(Deuda).all():
            d.fecha = date.today() - timedelta(days=20)
        s.commit()
    nueva = c["vc"].crear_venta_directa(c["cli"], 0, 0, [_item(c["A"], 1, 1000)])
    revisar(nueva.get("ok") is False and "mora" in nueva.get("error", ""), "con la deuda vencida esta bloqueado")
    revisar(c["dv"].anular(v["venta_id"], "error de digitacion").get("ok"), "se anula la factura vencida")
    revisar(c["vc"].crear_venta_directa(c["cli"], 1000, 0, [_item(c["A"], 1, 1000)]).get("ok"), "y ya puede comprar")


# ============================================================ D6
def escenario_d6():
    """Datos invalidos: se rechazan con mensaje y sin tocar nada."""
    c = _preparar()
    v = c["vc"].crear_venta_directa(c["cli"], 10000, 0, [_item(c["A"], 10, 1000)])
    otra = c["vc"].crear_venta_directa(c["cli"], 1000, 0, [_item(c["G"], 1, 1000)])
    ln = _lineas(c, v["venta_id"])[0]["venta_detalle_id"]
    ln_otra = _lineas(c, otra["venta_id"])[0]["venta_detalle_id"]
    antes = _foto()

    def malo(nombre, r):
        revisar(isinstance(r, dict) and r.get("ok") is False and bool(r.get("error")) and not r.get("excepcion"),
                f"{nombre}: se rechaza con mensaje ({str(r)[:90]})")
        revisar(_foto() == antes, f"{nombre}: no cambia nada")

    def seguro(fn, *a, **k):
        try:
            return fn(*a, **k)
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "excepcion": f"{type(e).__name__}: {str(e)[:60]}"}

    dv = c["dv"]
    for nombre, cantidad in (("mas de lo vendido", 11), ("cantidad cero", 0), ("cantidad negativa", -1),
                             ("cantidad NaN", float("nan")), ("cantidad infinita", float("inf")), ("cantidad en texto", "abc")):
        malo(nombre, seguro(dv.devolver, v["venta_id"], [{"venta_detalle_id": ln, "cantidad": cantidad}], "x"))
    malo("sin motivo", seguro(dv.devolver, v["venta_id"], [{"venta_detalle_id": ln, "cantidad": 1}], "   "))
    malo("sin lineas", seguro(dv.devolver, v["venta_id"], [], "x"))
    malo("linea de otra venta", seguro(dv.devolver, v["venta_id"], [{"venta_detalle_id": ln_otra, "cantidad": 1}], "x"))
    malo("linea que no existe", seguro(dv.devolver, v["venta_id"], [{"venta_detalle_id": 99999, "cantidad": 1}], "x"))
    malo("linea sin id", seguro(dv.devolver, v["venta_id"], [{"cantidad": 1}], "x"))
    malo("venta que no existe", seguro(dv.devolver, 99999, [{"venta_detalle_id": ln, "cantidad": 1}], "x"))
    malo("anular venta que no existe", seguro(dv.anular, 99999, "x"))
    malo("anular sin motivo", seguro(dv.anular, v["venta_id"], ""))
    # la misma linea dos veces en la misma peticion se suma: 6 + 6 > 10
    malo("la misma linea repetida que suma de mas",
         seguro(dv.devolver, v["venta_id"], [{"venta_detalle_id": ln, "cantidad": 6}, {"venta_detalle_id": ln, "cantidad": 6}], "x"))
    ok = seguro(dv.devolver, v["venta_id"], [{"venta_detalle_id": ln, "cantidad": 4}, {"venta_detalle_id": ln, "cantidad": 6}], "x")
    revisar(ok.get("ok") and ok["tipo"] == "total", "la misma linea repetida que SI cabe (4 + 6) se acepta como 10")


# ============================================================ D7
def escenario_d7():
    """Un fallo a mitad de la devolucion no deja nada a medias ni gasta el numero."""
    c = _preparar()
    v = c["vc"].crear_venta_directa(c["cli"], 0, 0, [_item(c["A"], 4, 1000), _item(c["G"], 2, 1000)])
    antes = _foto()
    import controllers.devolucion_controller as dcm

    real = dcm.registrar_movimiento
    n = {"i": 0}

    def _explota(*a, **k):
        n["i"] += 1
        if n["i"] == 2:
            raise RuntimeError("fallo inyectado")
        return real(*a, **k)

    dcm.registrar_movimiento = _explota
    try:
        try:
            c["dv"].anular(v["venta_id"], "x")
            revisar(False, "debia fallar")
        except RuntimeError:
            revisar(True, "el fallo llega a quien llamo")
    finally:
        dcm.registrar_movimiento = real
    revisar(_foto() == antes, "stock, deuda, movimientos, recibos, historial y contadores quedan como antes")
    r = c["dv"].anular(v["venta_id"], "reintento")
    revisar(r.get("ok") and r["consecutivo"] == v["consecutivo"] + 1, f"al reintentar sale el numero {v['consecutivo'] + 1} sin hueco ({r.get('consecutivo')})")


# ============================================================ D8
def escenario_d8():
    """Mercancia danada: se registra la devolucion pero el stock no vuelve."""
    c = _preparar()
    v = c["vc"].crear_venta_directa(c["cli"], 5000, 0, [_item(c["A"], 5, 1000)])
    ln = _lineas(c, v["venta_id"])[0]["venta_detalle_id"]
    movs_antes = _foto()["movs"]
    r = c["dv"].devolver(v["venta_id"], [{"venta_detalle_id": ln, "cantidad": 2}], "llego danado", reingresa_stock=False)
    revisar(r.get("ok") and casi(r["reembolso"], 2000), "la devolucion se registra y se reembolsa")
    revisar(_stock(c, "A") == 95, f"el stock NO sube (95) ({_stock(c, 'A')})")
    revisar(_foto()["movs"] == movs_antes, "y no se inventa un movimiento de inventario")
    revisar(c["ic"].verificar_cuadre() == [], "el cuadre sigue limpio")
    revisar(c["dv"].disponible(v["venta_id"])["lineas"][0]["disponible"] == 3, "pero esas 2 unidades ya no se pueden devolver otra vez")


# ============================================================ D9
def escenario_d9():
    """Presentaciones: devolver 1 canastilla devuelve 24 unidades al stock."""
    c = _preparar()
    pres = c["G"]["presentaciones"][0]
    v = c["vc"].crear_venta_directa(c["cli"], 57600, 0, [_item(c["G"], 2, 28800, factor=24, pres=pres)])
    revisar(_stock(c, "G") == 52, "2 canastillas vendidas: 100 - 48 = 52")
    ln = _lineas(c, v["venta_id"])[0]
    revisar(ln["cantidad"] == 2 and ln["presentacion_nombre"] == "Canastilla", "la linea se ve como 2 canastillas")
    r = c["dv"].devolver(v["venta_id"], [{"venta_detalle_id": ln["venta_detalle_id"], "cantidad": 1}], "una se rompio")
    revisar(casi(r["valor"], 28800), f"valor = 1 canastilla a su precio de factura ({r.get('valor')})")
    revisar(_stock(c, "G") == 76, f"vuelven 24 unidades: 76 ({_stock(c, 'G')})")
    revisar(c["ic"].verificar_cuadre() == [], "cuadre limpio")
    # precio de factura, no el actual
    c["pc"].editar(c["G"]["id"], "G", "Gaseosa", 9999, "unidad", 1, None, None,
                   [{"nombre": "Canastilla", "factor": 24, "precio": 99999, "es_predeterminada": False}])
    r2 = c["dv"].devolver(v["venta_id"], [{"venta_detalle_id": ln["venta_detalle_id"], "cantidad": 1}], "la otra")
    revisar(casi(r2["valor"], 28800), f"aunque el precio cambio, se devuelve al precio de la factura ({r2.get('valor')})")


ESCENARIOS = {
    "d2": ("D2  Anular una venta", escenario_d2),
    "d5": ("D5  Anular desbloquea al cliente moroso", escenario_d5),
    "d6": ("D6  Datos invalidos", escenario_d6),
    "d7": ("D7  Fallo a mitad de la devolucion", escenario_d7),
    "d8": ("D8  Mercancia danada: sin reingreso", escenario_d8),
    "d9": ("D9  Presentaciones y precio de factura", escenario_d9),
}

if __name__ == "__main__":
    arnes.ejecutar(__file__, ESCENARIOS, "DEVOLUCIONES - anulaciones y devoluciones de ventas")
