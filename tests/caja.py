"""Libreta de caja y conciliacion con lo vendido y cobrado.

    venv\\Scripts\\python tests\\caja.py
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

import _arnes as arnes
from _arnes import arrancar_base, casi, revisar


def _preparar():
    arrancar_base()
    from controllers.caja_controller import CajaController
    from controllers.cliente_controller import ClienteController
    from controllers.dashboard_controller import DashboardController
    from controllers.deuda_controller import DeudaController
    from controllers.devolucion_controller import DevolucionController
    from controllers.producto_controller import ProductoController
    from controllers.venta_controller import VentaController

    pc, cc = ProductoController(), ClienteController()
    pc.crear("A", "Arroz", 1000, 1000, "unidad", 1, None, None, [])
    return {"pid": pc.listar_dict()[0]["id"], "cli": cc.crear({"nombre": "Ana", "telefono": "300"})["id"],
            "cj": CajaController(), "vc": VentaController(), "dc": DeudaController(),
            "dv": DevolucionController(), "dash": DashboardController()}


def _item(c, n, precio=1000):
    return [{"producto_id": c["pid"], "cantidad": n, "precio_unitario": precio, "factor_presentacion": 1}]


# ============================================================ C1
def escenario_c1():
    """La conciliacion separa facturado, cobrado, abonos, reembolsos y libreta, y cuadra."""
    c = _preparar()
    c["vc"].crear_venta_directa(0, 6000, 0, _item(c, 6))                          # mostrador efectivo 6.000
    c["vc"].crear_venta_directa(0, 1000, 2000, _item(c, 3))                       # mostrador mixto 3.000
    v = c["vc"].crear_venta_directa(c["cli"], 4000, 0, _item(c, 10))              # credito 10.000, paga 4.000
    c["dc"].registrar_abono_general(c["cli"], 1500)                               # abono 1.500
    ln = c["dv"].disponible(v["venta_id"])["lineas"][0]["venta_detalle_id"]
    c["dv"].devolver(v["venta_id"], [{"venta_detalle_id": ln, "cantidad": 2}], "x")  # 2.000 a la deuda
    c["dv"].devolver(v["venta_id"], [{"venta_detalle_id": ln, "cantidad": 8}], "y")  # 8.000: 2.500 a deuda, 5.500 reembolso
    c["cj"].registrar("entra", 50000, "aporte")
    c["cj"].registrar("sale", 12000, "compra de surtido")

    r = c["cj"].conciliacion()
    revisar(casi(r["facturado"], 19000), f"facturado 19.000 ({r['facturado']})")
    revisar(casi(r["devuelto"], 10000), f"devuelto 10.000 ({r['devuelto']})")
    revisar(casi(r["cobrado_al_vender"]["efectivo"], 11000) and casi(r["cobrado_al_vender"]["electronico"], 2000)
            and casi(r["cobrado_al_vender"]["total"], 13000), f"cobrado al vender: 11.000 efectivo + 2.000 electronico ({r['cobrado_al_vender']})")
    revisar(casi(r["abonos"], 1500), f"abonos 1.500 ({r['abonos']})")
    revisar(casi(r["reembolsos"], 5500), f"reembolsos 5.500 ({r['reembolsos']})")
    revisar(casi(r["recibido_neto"], 13000 + 1500 - 5500), f"recibido neto = 13.000 + 1.500 - 5.500 ({r['recibido_neto']})")
    revisar(casi(r["pendiente_total"], 0), f"pendiente 0: la deuda se salda con abono y devoluciones ({r['pendiente_total']})")
    revisar(casi(r["libreta"]["entra"], 50000) and casi(r["libreta"]["sale"], 12000) and casi(r["libreta"]["saldo"], 38000),
            f"la libreta se muestra aparte, sin mezclarse ({r['libreta']})")
    # la misma cifra que el dashboard
    revisar(casi(r["recibido_neto"], c["dash"].resumen()["dinero_recaudado_mes"]), "y coincide con el 'recaudado del mes' del dashboard")
    # conservacion
    revisar(casi(r["facturado"] - r["devuelto"], r["cobrado_al_vender"]["total"] + r["abonos"] - r["reembolsos"] + r["pendiente_total"]),
            "facturado - devuelto = cobrado + abonos - reembolsos + pendiente")
    revisar(len(c["cj"].listar()) == 2, "y la libreta no recibio ningun apunte automatico (solo los 2 manuales)")


# ============================================================ C2
def escenario_c2():
    """Los rangos de fechas son [desde, hasta): el limite no cuenta dos veces."""
    c = _preparar()
    hoy = date.today()
    ayer = hoy - timedelta(days=1)
    c["vc"].crear_venta_directa(0, 5000, 0, _item(c, 5), fecha_iso=datetime.combine(ayer, datetime.min.time()).replace(hour=23, minute=59, second=59).isoformat())
    c["vc"].crear_venta_directa(0, 7000, 0, _item(c, 7), fecha_iso=datetime.combine(hoy, datetime.min.time()).isoformat())
    corte = datetime.combine(hoy, datetime.min.time()).isoformat()
    antes = c["cj"].conciliacion(desde_iso=None, hasta_iso=corte)
    desde = c["cj"].conciliacion(desde_iso=corte, hasta_iso=None)
    todo = c["cj"].conciliacion()
    revisar(casi(antes["facturado"], 5000) and casi(desde["facturado"], 7000),
            f"una venta a las 23:59:59 y otra a las 00:00:00 caen cada una en su dia ({antes['facturado']}/{desde['facturado']})")
    revisar(casi(antes["facturado"] + desde["facturado"], todo["facturado"]), "y las dos partes suman el total")
    # libreta: apuntes en el limite
    c["cj"].registrar("entra", 100, "ayer tarde", None, datetime.combine(ayer, datetime.min.time()).replace(hour=23, minute=59, second=59).isoformat())
    c["cj"].registrar("entra", 200, "hoy", None, corte)
    revisar([a["concepto"] for a in c["cj"].listar(desde_iso=corte)] == ["hoy"], "listar desde el corte trae solo lo de hoy")
    revisar([a["concepto"] for a in c["cj"].listar(hasta_iso=corte)] == ["ayer tarde"], "y hasta el corte, solo lo anterior")


# ============================================================ C3
def escenario_c3():
    """La libreta: saldo, edicion, borrado y orden."""
    c = _preparar()
    cj = c["cj"]
    revisar(cj.resumen()["hay_apuntes"] is False and cj.resumen()["saldo"] == 0, "vacia: saldo 0 y sin apuntes")
    a = cj.registrar("entra", 1000.456, "redondeo")["id"]
    revisar(casi(cj.listar()[0]["monto"], 1000.46, 0.001), "el monto se guarda con 2 decimales")
    cj.registrar("sale", 300, "gasto")
    revisar(casi(cj.resumen()["saldo"], 700.46, 0.001), "saldo = entradas - salidas")
    cj.editar(a, "sale", 50, "ahora es salida")
    revisar(casi(cj.resumen()["saldo"], -350, 0.001), "al editar una entrada a salida el saldo cambia como corresponde")
    revisar(len(cj.listar()) == 2, "y sigue habiendo 2 apuntes")
    revisar(cj.eliminar(a).get("ok") and casi(cj.resumen()["saldo"], -300), "borrar un apunte lo quita del saldo")
    revisar(cj.eliminar(a).get("ok") is False, "borrarlo dos veces avisa")
    r = cj.resumen()
    revisar(casi(r["sale_mes"], 300) and r["entra_mes"] == 0, "el resumen del mes cuenta lo anotado este mes")
    cj.registrar("entra", 999, "del mes pasado", None, (datetime.now().replace(day=1) - timedelta(days=3)).isoformat())
    r2 = cj.resumen()
    revisar(r2["entra_mes"] == 0 and casi(r2["saldo"], 699), f"un apunte del mes pasado cuenta en el saldo pero no en el mes ({r2})")


ESCENARIOS = {
    "c1": ("C1  Conciliacion: cada cifra por separado y cuadrando", escenario_c1),
    "c2": ("C2  Rangos de fechas sin contar el limite dos veces", escenario_c2),
    "c3": ("C3  Libreta de caja", escenario_c3),
}

if __name__ == "__main__":
    arnes.ejecutar(__file__, ESCENARIOS, "CAJA - libreta y conciliacion")
