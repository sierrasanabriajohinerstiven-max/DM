"""Libreta de caja y conciliacion con lo vendido y cobrado.

    venv\Scripts\python tests\caja.py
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
    "c3": ("C3  Libreta de caja", escenario_c3),
}

if __name__ == "__main__":
    arnes.ejecutar(__file__, ESCENARIOS, "CAJA - libreta y conciliacion")
