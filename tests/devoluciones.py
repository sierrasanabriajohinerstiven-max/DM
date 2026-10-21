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


# ============================================================ D1
def escenario_d1():
    """Devolucion parcial de una venta de contado."""
    c = _preparar()
    v = c["vc"].crear_venta_directa(c["cli"], 10000, 0, [_item(c["A"], 10, 1000)])
    revisar(_stock(c, "A") == 90, "tras vender 10, quedan 90")
    ln = _lineas(c, v["venta_id"])[0]
    revisar(ln["disponible"] == 10 and ln["devuelto"] == 0, "se pueden devolver las 10")

    r = c["dv"].devolver(v["venta_id"], [{"venta_detalle_id": ln["venta_detalle_id"], "cantidad": 3}], "no le gusto")
    revisar(r.get("ok"), f"la devolucion se registra ({r.get('error', '')})")
    revisar(r["tipo"] == "parcial", "es parcial")
    revisar(casi(r["valor"], 3000) and casi(r["aplicado_a_deuda"], 0) and casi(r["reembolso"], 3000),
            f"valor 3.000: nada de deuda que bajar, 3.000 de reembolso ({r['valor']}/{r['aplicado_a_deuda']}/{r['reembolso']})")
    revisar(_stock(c, "A") == 93, f"el stock sube solo en lo devuelto: 93 ({_stock(c, 'A')})")
    revisar(c["ic"].verificar_cuadre() == [], "el libro de inventario cuadra")

    # la factura original no cambia
    d = c["vc"].datos_factura(v["venta_id"])
    revisar(casi(d["total"], 10000) and d["items"][0]["cantidad"] == 10, "la factura original sigue diciendo 10 unidades y 10.000")
    # numeracion
    revisar(r["consecutivo"] == v["consecutivo"] + 1, f"la devolucion toma el numero siguiente de la serie ({r['consecutivo']})")
    filas = c["rc"].listar({"tipo": "devolucion"})
    revisar(len(filas) == 1 and filas[0]["tipo_etiqueta"] == "Devolución" and casi(filas[0]["total"], 3000),
            "aparece en el listado de recibos como Devolucion de 3.000")
    revisar(any("evoluci" in h["descripcion"] for h in __import__("controllers.historial_controller", fromlist=["x"]).HistorialController().listar()),
            "y queda en el historial")
    # dashboard
    res = c["dash"].resumen()
    revisar(casi(res["ventas_mes"]["monto"], 10000), f"el facturado sigue en 10.000 ({res['ventas_mes']['monto']})")
    revisar(casi(res["devuelto_mes"]["monto"], 3000), f"lo devuelto del mes: 3.000 ({res.get('devuelto_mes')})")
    revisar(casi(res["dinero_recaudado_mes"], 7000), f"lo recaudado descuenta el reembolso: 7.000 ({res['dinero_recaudado_mes']})")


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


# ============================================================ D3
def escenario_d3():
    """Venta a credito: la devolucion baja primero la deuda, lo que sobra es reembolso."""
    c = _preparar()
    v = c["vc"].crear_venta_directa(c["cli"], 4000, 0, [_item(c["A"], 10, 1000)])      # debe 6.000
    revisar(casi(c["dc"].listar_deudores()[0]["monto"], 6000), "debe 6.000")
    revisar(casi(c["dv"].disponible(v["venta_id"])["deuda_pendiente"], 6000),
            "disponible() informa lo que todavia debe de esa factura (para la vista previa)")
    ln = _lineas(c, v["venta_id"])[0]["venta_detalle_id"]

    r1 = c["dv"].devolver(v["venta_id"], [{"venta_detalle_id": ln, "cantidad": 5}], "devuelve la mitad")
    revisar(casi(r1["valor"], 5000) and casi(r1["aplicado_a_deuda"], 5000) and casi(r1["reembolso"], 0),
            f"5.000 de valor: todo a la deuda, sin reembolso ({r1.get('aplicado_a_deuda')}/{r1.get('reembolso')})")
    cartera = c["dc"].listar_deudores()[0]["monto"]
    revisar(casi(cartera, 1000), f"queda debiendo 1.000 ({cartera})")
    revisar(casi(c["dv"].disponible(v["venta_id"])["deuda_pendiente"], 1000), "y disponible() tambien dice 1.000")
    revisar(casi(c["dash"].resumen()["deudas_pendientes"]["monto"], 1000), "el dashboard dice lo mismo")
    revisar(casi(c["rc"].listar({"tipo": "venta"})[0]["pendiente"], 1000), "y el listado de facturas tambien")
    revisar(casi(sum(g["monto"] for g in c["dc"].listar_deudas_por_cliente(c["cli"])), 1000), "y el detalle por factura")

    r2 = c["dv"].devolver(v["venta_id"], [{"venta_detalle_id": ln, "cantidad": 5}], "devuelve el resto")
    revisar(r2["tipo"] == "total", "devolver el resto la completa")
    revisar(casi(r2["aplicado_a_deuda"], 1000) and casi(r2["reembolso"], 4000),
            f"1.000 saldan la deuda y 4.000 (lo que ya pago) son reembolso ({r2.get('aplicado_a_deuda')}/{r2.get('reembolso')})")
    revisar(c["dc"].listar_deudores() == [], "el cliente ya no debe nada")
    res = c["dash"].resumen()
    revisar(casi(res["deudas_pendientes"]["monto"], 0) and casi(res["dinero_recaudado_mes"], 0),
            f"recaudado neto 0 (cobro 4.000 y devolvio 4.000): ({res['dinero_recaudado_mes']})")
    revisar(c["rc"].listar({"tipo": "venta"})[0]["pendiente"] == 0, "la factura ya no figura con saldo")


# ============================================================ D4
def escenario_d4():
    """Con abonos de por medio: se reembolsa lo que de verdad pago el cliente."""
    c = _preparar()
    v = c["vc"].crear_venta_directa(c["cli"], 0, 0, [_item(c["A"], 10, 1000)])         # debe 10.000
    c["dc"].registrar_abono_general(c["cli"], 3000)                                    # debe 7.000
    r = c["dv"].anular(v["venta_id"], "cliente se arrepintio")
    revisar(casi(r["aplicado_a_deuda"], 7000) and casi(r["reembolso"], 3000),
            f"anular: 7.000 de deuda condonada y 3.000 que habia abonado son reembolso ({r.get('aplicado_a_deuda')}/{r.get('reembolso')})")
    revisar(c["dc"].listar_deudores() == [], "no queda deuda")
    # conservacion: facturado - devuelto = recibido + abonos - reembolsos + pendiente
    res = c["dash"].resumen()
    revisar(casi(res["ventas_mes"]["monto"] - res["devuelto_mes"]["monto"], 0)
            and casi(res["dinero_recaudado_mes"], 0), "facturado - devuelto = 0 y recaudado neto = 0")
    # un abono nuevo sobre algo ya devuelto no se puede
    revisar(c["dc"].registrar_abono_general(c["cli"], 100).get("ok") is False, "ya no se puede abonar a una deuda anulada")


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


# ============================================================ D10
def escenario_d10():
    """Listados y recibos con devoluciones: nada se rompe y los totales cuadran."""
    c = _preparar()
    v1 = c["vc"].crear_venta_directa(c["cli"], 10000, 0, [_item(c["A"], 10, 1000)])
    v2 = c["vc"].crear_venta_directa(c["cli"], 2000, 0, [_item(c["A"], 4, 1000)])           # debe 2.000
    c["dc"].registrar_abono_general(c["cli"], 500)
    c["dv"].anular(v1["venta_id"], "a")
    ln2 = _lineas(c, v2["venta_id"])[0]["venta_detalle_id"]
    c["dv"].devolver(v2["venta_id"], [{"venta_detalle_id": ln2, "cantidad": 1}], "b")

    todos = c["rc"].listar()
    tipos = sorted({f["tipo"] for f in todos})
    revisar(tipos == ["abono_cliente", "devolucion", "venta"] or tipos == ["devolucion", "venta"],
            f"el listado general mezcla ventas y devoluciones sin romperse ({tipos})")
    dev = next(f for f in todos if f["tipo"] == "devolucion")
    revisar(dev["numero_crudo"] > v2["consecutivo"] - 1 and dev["contraparte"] == "Ana", "la devolucion muestra el cliente")
    imp = c["rc"].datos_impresion(dev["numero_crudo"])
    revisar(imp.get("ok") is False and imp.get("error"), "pedir imprimir una devolucion da un mensaje claro (aun sin plantilla), no una excepcion")
    t = c["rc"].totales(todos)
    revisar(casi(t["facturado"], 14000) and casi(t["devuelto"], 11000), f"totales del pie de la pantalla: facturado 14.000, devuelto 11.000 ({t})")
    # conservacion global con devoluciones
    from database.db import SessionLocal
    from models.abono_cliente import AbonoCliente
    with SessionLocal() as s:
        abonos = sum(a.monto for a in s.query(AbonoCliente).all())
    facturas = c["rc"].listar({"tipo": "venta"})
    recibido = sum(f["recibido"] for f in facturas)
    pendiente = sum(f["pendiente"] for f in facturas)
    from models.devolucion import Devolucion
    with SessionLocal() as s:
        reembolsos = sum(d.reembolso for d in s.query(Devolucion).all())
        devuelto = sum(d.valor for d in s.query(Devolucion).all())
    revisar(casi(t["facturado"] - devuelto, recibido + abonos - reembolsos + pendiente),
            f"facturado - devuelto = recibido + abonos - reembolsos + pendiente ({t['facturado'] - devuelto} vs {recibido + abonos - reembolsos + pendiente})")


# ============================================================ D11
def escenario_d11():
    """Una base de una version anterior (sin las tablas nuevas) puede devolver."""
    import os
    import sqlite3
    from pathlib import Path

    from migraciones import DATOS_STITH, FIXTURES

    ruta = Path(os.environ["DM_DATA_DIR"]) / "dm.db"
    con = sqlite3.connect(ruta)
    con.executescript((FIXTURES / "esquema_stith.sql").read_text(encoding="utf-8"))
    con.executescript(DATOS_STITH)
    con.commit()
    con.close()
    from database.db import init_db, verificar_integridad

    init_db()
    con = sqlite3.connect(ruta)
    cols = {f[1] for f in con.execute("PRAGMA table_info(deudas)")}
    tablas = {f[0] for f in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    rec = {f[1] for f in con.execute("PRAGMA table_info(recibos)")}
    con.close()
    revisar("monto_devuelto" in cols and "devoluciones" in tablas and "devolucion_detalle" in tablas and "devolucion_id" in rec,
            "la migracion agrega las tablas y columnas de devoluciones")

    from controllers.dashboard_controller import DashboardController
    from controllers.deuda_controller import DeudaController
    from controllers.devolucion_controller import DevolucionController

    dv = DevolucionController()
    ln = dv.disponible(1)["lineas"]
    revisar(len(ln) == 2, "la venta 1 migrada tiene sus 2 lineas devolvibles")
    r = dv.anular(1, "prueba sobre base migrada")        # venta 1: total 10.200, abonado 500, debe 5.700
    revisar(r.get("ok") and casi(r["valor"], 10200) and casi(r["aplicado_a_deuda"], 5700) and casi(r["reembolso"], 4500),
            f"anular una venta migrada: 5.700 de deuda y 4.500 de reembolso ({r})")
    revisar(DeudaController().listar_deudores() == [], "la cartera migrada queda en cero")
    revisar(verificar_integridad() == {"integridad": [], "referencias_rotas": []}, "la base queda sana")
    revisar(casi(DashboardController().resumen()["deudas_pendientes"]["monto"], 0), "el dashboard lo refleja")


# ============================================================ D12
def escenario_d12():
    """Se puede devolver de una presentacion que despues se quito del producto."""
    c = _preparar()
    pres = c["G"]["presentaciones"][0]
    v = c["vc"].crear_venta_directa(c["cli"], 57600, 0, [_item(c["G"], 2, 28800, factor=24, pres=pres)])
    r = c["pc"].editar(c["G"]["id"], "G", "Gaseosa", 1300, "unidad", 1, None, None, [])   # sin presentaciones
    revisar(r.get("ok"), f"se quitan todas las presentaciones del producto ({r.get('error', '')})")
    ln = _lineas(c, v["venta_id"])[0]
    revisar(ln["presentacion_nombre"] == "Canastilla" and ln["factor"] == 24,
            "la linea de la venta sigue diciendo canastilla de 24")
    d = c["dv"].devolver(v["venta_id"], [{"venta_detalle_id": ln["venta_detalle_id"], "cantidad": 1}], "x")
    revisar(d.get("ok") and casi(d["valor"], 28800), f"se devuelve 1 canastilla de una presentacion que ya no existe ({d.get('error', '')})")
    revisar(_stock(c, "G") == 76, f"y vuelven 24 unidades al stock ({_stock(c, 'G')})")
    revisar(c["ic"].verificar_cuadre() == [], "cuadre limpio")


ESCENARIOS = {
    "d1": ("D1  Devolucion parcial de una venta de contado", escenario_d1),
    "d2": ("D2  Anular una venta", escenario_d2),
    "d3": ("D3  Devolucion sobre una venta a credito", escenario_d3),
    "d4": ("D4  Anular con abonos de por medio", escenario_d4),
    "d5": ("D5  Anular desbloquea al cliente moroso", escenario_d5),
    "d6": ("D6  Datos invalidos", escenario_d6),
    "d7": ("D7  Fallo a mitad de la devolucion", escenario_d7),
    "d8": ("D8  Mercancia danada: sin reingreso", escenario_d8),
    "d9": ("D9  Presentaciones y precio de factura", escenario_d9),
    "d10": ("D10 Listados, totales y conservacion", escenario_d10),
    "d11": ("D11 Sobre una base migrada", escenario_d11),
    "d12": ("D12 Devolver de una presentacion que ya no existe", escenario_d12),
}

if __name__ == "__main__":
    arnes.ejecutar(__file__, ESCENARIOS, "DEVOLUCIONES - anulaciones y devoluciones de ventas")
