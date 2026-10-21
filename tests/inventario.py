"""Inventario: edicion de productos con historial, alertas y autocompletado externo.

    venv\\Scripts\\python tests\\inventario.py
"""
from __future__ import annotations

import io
import json
import socket

import _arnes as arnes
from _arnes import arrancar_base, casi, revisar


def _preparar():
    arrancar_base()
    from controllers.cliente_controller import ClienteController
    from controllers.producto_controller import ProductoController
    from controllers.venta_controller import VentaController

    pc, cc = ProductoController(), ClienteController()
    r = pc.crear("G", "Gaseosa", 1300, 100, "unidad", 10, None, None, [
        {"nombre": "Canastilla", "factor": 24, "precio": 28800, "es_predeterminada": True},
        {"nombre": "Six pack", "factor": 6, "precio": 7000, "es_predeterminada": False},
    ])
    cli = cc.crear({"nombre": "Ana", "telefono": "300"})["id"]
    prod = next(p for p in pc.listar_dict() if p["id"] == r["id"])
    return {"pc": pc, "vc": VentaController(), "cli": cli, "prod": prod}


def _pres(c):
    p = next(p for p in c["pc"].listar_dict() if p["codigo"] == "G")
    return {x["nombre"]: x for x in p["presentaciones"]}


def _editar(c, presentaciones, nombre="Gaseosa", precio=1300):
    return c["pc"].editar(c["prod"]["id"], "G", nombre, precio, "unidad", 10, None, None, presentaciones)


# ============================================================ I1
def escenario_i1():
    """Editar un producto cuyas presentaciones ya se vendieron no rompe ni toca el historial."""
    c = _preparar()
    pres = _pres(c)
    v = c["vc"].crear_venta_directa(c["cli"], 57600, 0, [{
        "producto_id": c["prod"]["id"], "cantidad": 2, "precio_unitario": 28800, "factor_presentacion": 24,
        "presentacion_id": pres["Canastilla"]["id"], "presentacion_nombre": "Canastilla"}])
    revisar(v.get("ok"), "se vende por canastilla")
    id_canastilla = pres["Canastilla"]["id"]

    def intentar(**kw):
        try:
            return _editar(c, **kw)
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "excepcion": f"{type(e).__name__}: {str(e)[:70]}"}

    # 1) cambiar solo el nombre del producto: la interfaz reenvia las mismas presentaciones
    r = intentar(presentaciones=[
        {"nombre": "Canastilla", "factor": 24, "precio": 28800, "es_predeterminada": True},
        {"nombre": "Six pack", "factor": 6, "precio": 7000, "es_predeterminada": False}], nombre="Gaseosa Cola")
    revisar(r.get("ok"), f"cambiar el nombre de un producto ya vendido por presentacion funciona ({r.get('excepcion', r.get('error', ''))})")

    # 2) subir el precio de la canastilla: misma presentacion (mismo id), precio nuevo
    r = intentar(presentaciones=[
        {"nombre": "Canastilla", "factor": 24, "precio": 30000, "es_predeterminada": True},
        {"nombre": "Six pack", "factor": 6, "precio": 7000, "es_predeterminada": False}])
    revisar(r.get("ok"), f"cambiar el precio de la canastilla funciona ({r.get('excepcion', r.get('error', ''))})")
    ahora = _pres(c)
    revisar(ahora["Canastilla"]["id"] == id_canastilla and casi(ahora["Canastilla"]["precio"], 30000),
            "la presentacion conserva su identidad y toma el precio nuevo")

    # 3) quitar la canastilla (ya vendida): la factura vieja sigue explicandose
    r = intentar(presentaciones=[{"nombre": "Six pack", "factor": 6, "precio": 7000, "es_predeterminada": False}])
    revisar(r.get("ok"), f"quitar una presentacion que ya se vendio funciona ({r.get('excepcion', r.get('error', ''))})")
    f = c["vc"].datos_factura(v["venta_id"])
    revisar(f["ok"] and f["items"][0]["descripcion"] == "Canastilla" and casi(f["total"], 57600),
            "la factura vieja sigue diciendo 'Canastilla' y 57.600")
    from database.db import SessionLocal
    from models.venta import VentaDetalle

    with SessionLocal() as s:
        linea = s.query(VentaDetalle).filter(VentaDetalle.venta_id == v["venta_id"]).one()
        revisar((linea.presentacion_nombre, linea.factor_presentacion, linea.cantidad, linea.precio_unitario)
                == ("Canastilla", 24.0, 2.0, 28800.0),
                "la linea vieja conserva nombre, factor, cantidad y precio de la factura")
        revisar(linea.presentacion_id is None, "y suelta la referencia a la presentacion que ya no existe")

    from controllers.inventario_controller import InventarioController
    from database.db import verificar_integridad

    revisar(InventarioController().verificar_cuadre() == [], "el inventario cuadra")
    revisar(verificar_integridad() == {"integridad": [], "referencias_rotas": []}, "sin referencias rotas")


# ============================================================ I2
def escenario_i2():
    """Autocompletado desde Open Food Facts: ningun fallo externo afecta a lo local."""
    import urllib.error
    import urllib.request

    from utils.codigo_barras_externo import buscar_producto_externo

    class Respuesta(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def con_respuesta(cuerpo: bytes):
        return lambda *a, **k: Respuesta(cuerpo)

    def lanza(exc):
        def _f(*a, **k):
            raise exc
        return _f

    bueno = json.dumps({"status": 1, "product": {
        "product_name": "gaseosa cola", "brands": "Marca,Otra", "categories": "Bebidas,Gaseosas",
        "product_quantity": "1500", "product_quantity_unit": "ml"}}).encode()
    casos = {
        "sin conexion": lanza(urllib.error.URLError("sin internet")),
        "tiempo agotado (socket)": lanza(socket.timeout("timed out")),
        "tiempo agotado (TimeoutError)": lanza(TimeoutError("timed out")),
        "HTTP 500": lanza(urllib.error.HTTPError("u", 500, "error", {}, None)),
        "HTTP 404": lanza(urllib.error.HTTPError("u", 404, "no existe", {}, None)),
        "conexion reiniciada": lanza(ConnectionResetError("reset")),
        "respuesta vacia": con_respuesta(b""),
        "no es JSON": con_respuesta(b"<html>pagina de error</html>"),
        "JSON que es una lista": con_respuesta(b"[1, 2, 3]"),
        "JSON null": con_respuesta(b"null"),
        "JSON numero": con_respuesta(b"42"),
        "status 0": con_respuesta(json.dumps({"status": 0}).encode()),
        "producto null": con_respuesta(json.dumps({"status": 1, "product": None}).encode()),
        "producto sin nombre": con_respuesta(json.dumps({"status": 1, "product": {"product_name": ""}}).encode()),
        "campos con tipos inesperados": con_respuesta(json.dumps({"status": 1, "product": {
            "product_name": 12345, "brands": ["a", "b"], "categories": 7, "product_quantity": [1], "product_quantity_unit": 5}}).encode()),
        "cuerpo gigante (5 MB)": con_respuesta(b"[" + b"1," * 2_500_000 + b"1]"),
        "bytes que no son UTF-8": con_respuesta(b"\xff\xfe\x00 no es texto"),
    }
    real = urllib.request.urlopen
    try:
        for nombre, falso in casos.items():
            urllib.request.urlopen = falso
            try:
                r = buscar_producto_externo("7701234567890")
                revisar(r is None or isinstance(r, dict), f"{nombre}: devuelve None o un dict, sin excepcion")
            except Exception as e:  # noqa: BLE001
                revisar(False, f"{nombre}: NO debe lanzar excepcion [{type(e).__name__}: {str(e)[:60]}]")

        urllib.request.urlopen = con_respuesta(bueno)
        r = buscar_producto_externo("7701234567890")
        revisar(r and r["nombre"] == "Marca Gaseosa Cola" and r["cantidad_unidad"] == "mililitro" and r["cantidad_valor"] == 1500.0,
                f"una respuesta buena se interpreta bien ({r})")
        vistos = []
        urllib.request.urlopen = lambda req, **k: (vistos.append(req.full_url), Respuesta(b'{"status": 0}'))[1]
        for malo in ("../../etc/passwd", "770; DROP TABLE", "77 01", "7701234567890/../x", "", "   ", "١٢٣"):
            buscar_producto_externo(malo)
        revisar(not vistos, f"codigos que no son solo digitos nunca llegan a la red ({vistos})")
        buscar_producto_externo("7701234567890")
        revisar(vistos == ["https://world.openfoodfacts.org/api/v2/product/7701234567890.json"],
                "y la direccion consultada es siempre el host fijo con el codigo")
    finally:
        urllib.request.urlopen = real


# ============================================================ I3
def escenario_i3():
    """Alertas de stock bajo: leida, silenciada y que reaparece si empeora."""
    arrancar_base()
    from controllers.dashboard_controller import DashboardController
    from controllers.inventario_controller import InventarioController
    from controllers.producto_controller import ProductoController

    pc, ic, dash = ProductoController(), InventarioController(), DashboardController()
    pc.crear("A", "Arroz", 3800, 8, "libra", 10, None, None, [])        # 8 < 10: alerta
    pc.crear("B", "Frijol", 5000, 50, "libra", 10, None, None, [])      # sin alerta
    a = next(p for p in pc.listar_dict() if p["codigo"] == "A")["id"]

    al = dash.productos_bajo_stock()
    revisar([x["nombre"] for x in al] == ["Arroz"] and not al[0]["leida"], "solo el producto bajo minimo da alerta, sin leer")
    dash.marcar_notificaciones_leidas()
    revisar(dash.productos_bajo_stock()[0]["leida"], "al marcarla leida sigue visible pero ya no es nueva")
    dash.silenciar_notificaciones()
    revisar(dash.productos_bajo_stock() == [], "al silenciarla desaparece")
    ic.registrar_ajuste(a, 9, "conteo")                                   # mejora: sigue oculta
    revisar(dash.productos_bajo_stock() == [], "si el stock mejora un poco sigue sin avisar")
    ic.registrar_ajuste(a, 3, "se perdio")                                # empeora respecto al silenciado
    al = dash.productos_bajo_stock()
    revisar(len(al) == 1 and not al[0]["leida"], "pero si empeora, vuelve a avisar como nueva")
    ic.registrar_produccion(a, 100, "compra")
    revisar(dash.productos_bajo_stock() == [], "y al reponer el producto la alerta desaparece")
    revisar(pc.productos_bajo_stock() == [], "la lista de bajo stock del inventario coincide")


# ============================================================ I4
def escenario_i4():
    """Eliminar productos: sin historial se borra completo; con ventas o deudas, no."""
    c = _preparar()
    pc, ic = c["pc"], None
    from controllers.inventario_controller import InventarioController
    from database.db import SessionLocal
    from models.movimiento_inventario import MovimientoInventario
    from models.presentacion_producto import PresentacionProducto

    ic = InventarioController()
    r = pc.crear("T", "Temporal", 100, 5, "unidad", 1, None, "111", [{"nombre": "Caja", "factor": 10, "precio": 900}])
    pid = r["id"]
    ic.registrar_ajuste(pid, 9, "conteo")
    revisar(pc.eliminar(pid).get("ok"), "un producto sin ventas ni deudas se elimina")
    with SessionLocal() as s:
        revisar(s.query(MovimientoInventario).filter(MovimientoInventario.producto_id == pid).count() == 0,
                "se lleva su libro de movimientos")
        revisar(s.query(PresentacionProducto).filter(PresentacionProducto.producto_id == pid).count() == 0,
                "y sus presentaciones")
    revisar(pc.buscar_por_codigo_barras("111") is None, "y el codigo de barras queda libre")
    revisar(pc.crear("T2", "Otro con el mismo codigo", 100, 0, "unidad", 1, None, "111", []).get("ok"),
            "se puede reutilizar ese codigo de barras en otro producto")
    revisar(ic.verificar_cuadre() == [], "el cuadre no se altera")

    c["vc"].crear_venta_directa(c["cli"], 1300, 0, [{"producto_id": c["prod"]["id"], "cantidad": 1, "precio_unitario": 1300, "factor_presentacion": 1}])
    r = pc.eliminar(c["prod"]["id"])
    revisar(r.get("ok") is False and r.get("detalles"), "un producto vendido NO se elimina y dice por que")


# ============================================================ I5
def escenario_i5():
    """Conversion de presentaciones: stock equivalente, busqueda y duplicados."""
    c = _preparar()
    pc = c["pc"]
    p = next(x for x in pc.listar_dict() if x["codigo"] == "G")
    eq = {x["nombre"]: x["stock_equivalente"] for x in p["presentaciones"]}
    revisar(casi(eq["Canastilla"], 100 / 24, 1e-6) and casi(eq["Six pack"], 100 / 6, 1e-6),
            f"100 unidades = 4,17 canastillas = 16,67 six packs ({eq})")
    pc.crear("B", "Gaseosa Cola 400ml", 1300, 0, "unidad", 1, None, "7700000000001", [])
    revisar(pc.buscar_por_codigo_barras("7700000000001").nombre == "Gaseosa Cola 400ml", "se encuentra por codigo de barras")
    revisar(pc.buscar_por_codigo_barras("  7700000000001 ") is not None, "ignorando espacios")
    revisar(pc.buscar_por_codigo_barras("") is None and pc.buscar_por_codigo_barras(None) is None, "un codigo vacio no encuentra nada")
    parecidos = pc.sugerir_duplicados("Gaseosa Cola 400 ml")
    revisar(any(x["codigo"] == "B" for x in parecidos), f"avisa de un nombre casi igual ({parecidos})")
    revisar(pc.sugerir_duplicados("Detergente en polvo") == [], "y no inventa parecidos")
    revisar(pc.sugerir_duplicados("") == [], "con el nombre vacio no sugiere nada")
    # el siguiente codigo no choca con los no numericos
    pc.crear("ABC", "Con codigo texto", 1, 0, "unidad", 1, None, None, [])
    nuevo = pc.siguiente_codigo()
    revisar(nuevo.isdigit() and len(nuevo) == 5, f"el siguiente codigo automatico es numerico de 5 cifras ({nuevo})")
    revisar(pc.crear("", "Sin codigo", 1, 0, "unidad", 1, None, None, []).get("ok"), "crear sin codigo asigna uno solo")


ESCENARIOS = {
    "i1": ("I1  Editar un producto ya vendido por presentacion", escenario_i1),
    "i2": ("I2  Autocompletado externo ante fallos", escenario_i2),
    "i3": ("I3  Alertas de stock bajo", escenario_i3),
    "i4": ("I4  Eliminar productos", escenario_i4),
    "i5": ("I5  Presentaciones, busqueda y duplicados", escenario_i5),
}

if __name__ == "__main__":
    arnes.ejecutar(__file__, ESCENARIOS, "INVENTARIO - productos, alertas y autocompletado")
