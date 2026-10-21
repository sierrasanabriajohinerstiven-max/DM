"""Lo que se imprime: el total en letras y los datos de facturas y recibos.

    venv\\Scripts\\python tests\\documentos.py
"""
from __future__ import annotations

import json

import _arnes as arnes
from _arnes import arrancar_base, casi, revisar


# ============================================================ L1
def escenario_l1():
    """El total en letras se escribe en español correcto."""
    from utils.numero_a_letras import pesos_en_letras

    esperado = {
        0: "Cero pesos m/cte.",
        1: "Un peso m/cte.",
        2: "Dos pesos m/cte.",
        15: "Quince pesos m/cte.",
        21: "Veintiún pesos m/cte.",
        30: "Treinta pesos m/cte.",
        31: "Treinta y un pesos m/cte.",
        100: "Cien pesos m/cte.",
        101: "Ciento un pesos m/cte.",
        999: "Novecientos noventa y nueve pesos m/cte.",
        1000: "Mil pesos m/cte.",
        1001: "Mil un pesos m/cte.",
        1021: "Mil veintiún pesos m/cte.",
        21000: "Veintiún mil pesos m/cte.",
        21001: "Veintiún mil un pesos m/cte.",
        61500: "Sesenta y un mil quinientos pesos m/cte.",
        28800: "Veintiocho mil ochocientos pesos m/cte.",
        100000: "Cien mil pesos m/cte.",
        101000: "Ciento un mil pesos m/cte.",
        1000000: "Un millón de pesos m/cte.",
        1000001: "Un millón un pesos m/cte.",
        1500000: "Un millón quinientos mil pesos m/cte.",
        2000000: "Dos millones de pesos m/cte.",
        21000000: "Veintiún millones de pesos m/cte.",
        1000000000: "Mil millones de pesos m/cte.",
        1000000000000: "Un billón de pesos m/cte.",
        2000000000000: "Dos billones de pesos m/cte.",
        1999.8: "Dos mil pesos m/cte.",
    }
    for monto, texto in esperado.items():
        try:
            obtenido = pesos_en_letras(monto)
        except Exception as e:  # noqa: BLE001
            obtenido = f"EXCEPCION {type(e).__name__}"
        revisar(obtenido == texto, f"{monto!r} -> «{obtenido}» (esperado «{texto}»)")


# ============================================================ L2
def escenario_l2():
    """Ningun monto permitido por la aplicacion rompe la factura, y el texto siempre es limpio."""
    from utils.numeros import LIMITE_DINERO
    from utils.numero_a_letras import pesos_en_letras

    muestras = list(range(0, 3001)) + [10 ** k + d for k in range(4, 15) for d in (-1, 0, 1)] \
        + [int(LIMITE_DINERO), int(LIMITE_DINERO) - 1, 999_999_999_999_999]
    fallos = []
    for n in muestras:
        try:
            t = pesos_en_letras(n)
        except Exception as e:  # noqa: BLE001
            fallos.append((n, type(e).__name__))
            continue
        if ("  " in t or not t[0].isupper() or not t.endswith(("pesos m/cte.", "peso m/cte.")) or " uno pesos" in t
                or " uno mil" in t or "unos" in t):
            fallos.append((n, t))
    revisar(not fallos, f"{len(muestras)} montos de 0 a 1e15 dan un texto limpio y sin excepcion ({fallos[:3]})")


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
    "l1": ("L1  Total en letras", escenario_l1),
    "l2": ("L2  Total en letras en todo el rango permitido", escenario_l2),
    "l3": ("L3  Datos de factura con caracteres raros", escenario_l3),
}

if __name__ == "__main__":
    arnes.ejecutar(__file__, ESCENARIOS, "DOCUMENTOS - texto y datos de lo que se imprime")
