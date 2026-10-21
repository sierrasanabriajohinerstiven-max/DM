"""Lo que se imprime: el total en letras y los datos de facturas y recibos.

    venv\\Scripts\\python tests\\documentos.py
"""
from __future__ import annotations

import json

import _arnes as arnes
from _arnes import arrancar_base, casi, revisar


# ============================================================ L3
def escenario_l3():
    """Datos de la factura con caracteres raros, textos largos y campos vacios."""
    arrancar_base()
    from controllers.cliente_controller import ClienteController
    from controllers.deuda_controller import DeudaController
    from controllers.producto_controller import ProductoController
    from controllers.recibo_controller import ReciboController
    from controllers.venta_controller import VentaController

    pc, cc = ProductoController(), ClienteController()
    raros = ['Gaseosa "Cola" <b>1.5L</b> & más', "Ñandú — café ☕ 100% (grande)", "x" * 300, "línea\ncon salto",
             "</script><img src=x onerror=alert(1)>"]
    ids = []
    for i, nombre in enumerate(raros):
        r = pc.crear(f"P{i}", nombre, 1000 + i, 100, "unidad", 1, None, None, [])
        revisar(r.get("ok"), f"se crea el producto con nombre raro #{i} ({r.get('error', '')})")
        ids.append(r["id"])
    cli = cc.crear({"nombre": 'Doña "Ñ" <Perez> & Hijos', "telefono": "3001234567"})["id"]
    sin_datos = cc.crear({"nombre": "Solo nombre", "telefono": "1"})["id"]

    vc = VentaController()
    items = [{"producto_id": p, "cantidad": 2, "precio_unitario": 1000, "factor_presentacion": 1} for p in ids]
    v = vc.crear_venta_directa(cli, 1000, 0, items)
    revisar(v.get("ok"), f"la venta con nombres raros se registra ({v.get('error', '')})")
    datos = vc.datos_factura(v["venta_id"])
    revisar(datos.get("ok"), "los datos de la factura se arman")
    try:
        texto = json.dumps(datos, ensure_ascii=False)
        revisar(json.loads(texto)["items"][0]["nombre"] == raros[0], "van a la plantilla como JSON valido y sin perder caracteres")
    except (TypeError, ValueError) as e:
        revisar(False, f"los datos de la factura son serializables a JSON ({e})")
    revisar(casi(datos["total"], 10000, 0.01) and "Diez mil" in datos["total_letras"], "el total y el total en letras coinciden")

    # cliente con casi todo vacio
    v2 = vc.crear_venta_directa(sin_datos, 1000, 0, items[:1])
    d2 = vc.datos_factura(v2["venta_id"])
    revisar(d2.get("ok") and d2["cliente"]["documento"] == "" and d2["cliente"]["direccion"] == "",
            "un cliente sin documento ni direccion da campos vacios, no errores")

    # factura con muchas lineas (paginacion de la plantilla)
    muchos = []
    for i in range(60):
        r = pc.crear(f"M{i:03d}", f"Producto de relleno {i}", 500, 100, "unidad", 1, None, None, [])
        muchos.append({"producto_id": r["id"], "cantidad": 1, "precio_unitario": 500, "factor_presentacion": 1})
    v3 = vc.crear_venta_directa(cli, 30000, 0, muchos)
    d3 = vc.datos_factura(v3["venta_id"])
    revisar(v3.get("ok") and len(d3["items"]) == 60 and casi(d3["total"], 30000), "una venta de 60 lineas se arma completa")

    # recibo de abono sobre esa venta con datos raros
    DeudaController()
    rc = ReciboController()
    revisar(rc.datos_impresion(v["consecutivo"]).get("ok"), "se puede pedir la impresion por numero de recibo")
    revisar(rc.datos_impresion(999999).get("ok") is False, "un numero de recibo que no existe da un mensaje, no una excepcion")
    revisar(vc.datos_factura(999999).get("ok") is False, "una venta que no existe da un mensaje, no una excepcion")


ESCENARIOS = {
    "l3": ("L3  Datos de factura con caracteres raros", escenario_l3),
}

if __name__ == "__main__":
    arnes.ejecutar(__file__, ESCENARIOS, "DOCUMENTOS - texto y datos de lo que se imprime")
