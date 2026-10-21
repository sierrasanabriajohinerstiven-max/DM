"""Coherencia: la misma cifra sale igual en pantalla, en la base y en el papel.

    venv\\Scripts\\python tests\\coherencia.py

Cada cifra importante (lo que se debe, lo facturado, lo recaudado) se obtiene por
todos los caminos por los que la aplicacion la muestra y se comparan entre si.
"""
from __future__ import annotations

import _arnes as arnes
from _arnes import arrancar_base, casi, revisar


def _preparar():
    arrancar_base()
    from controllers.cliente_controller import ClienteController
    from controllers.dashboard_controller import DashboardController
    from controllers.deuda_controller import DeudaController
    from controllers.producto_controller import ProductoController
    from controllers.recibo_controller import ReciboController
    from controllers.venta_controller import VentaController

    pc, cc = ProductoController(), ClienteController()
    pc.crear("A", "Arroz", 1000, 10000, "unidad", 1, None, None, [])
    pid = pc.listar_dict()[0]["id"]
    clientes = {n: cc.crear({"nombre": n, "telefono": "300"})["id"] for n in ("Ana", "Beto", "Cami")}
    return {"pid": pid, "cli": clientes, "vc": VentaController(), "dc": DeudaController(),
            "rc": ReciboController(), "dash": DashboardController()}


def _vender(c, cliente, cantidad, efectivo, electronico=0):
    r = c["vc"].crear_venta_directa(
        c["cli"][cliente] if cliente else 0, efectivo, electronico,
        [{"producto_id": c["pid"], "cantidad": cantidad, "precio_unitario": 1000, "factor_presentacion": 1}])
    assert r.get("ok"), r
    return r


def _pendiente_factura(c, consecutivo) -> float:
    fila = next(f for f in c["rc"].listar({"tipo": "venta"}) if f["numero_crudo"] == consecutivo)
    return fila["pendiente"]


# ============================================================ K3
def escenario_k3():
    """El saldo impreso en el recibo de abono coincide con la cartera de ese momento."""
    c = _preparar()
    dc, rc = c["dc"], c["rc"]
    _vender(c, "Ana", 10, 0)                   # debe 10.000
    grupo = dc.listar_deudas_por_cliente(c["cli"]["Ana"])[0]
    a1 = dc.registrar_abono(c["cli"]["Ana"], grupo["id"], 3000)
    r1 = rc.datos_abono_cliente(a1["abono_id"])
    revisar(casi(r1["deuda_pendiente"], 7000, 0.01) and casi(r1["total_abonado"], 3000, 0.01),
            f"recibo 1: abona 3.000 y quedan 7.000 ({r1['total_abonado']} / {r1['deuda_pendiente']})")
    a2 = dc.registrar_abono(c["cli"]["Ana"], grupo["id"], 7000)
    r2 = rc.datos_abono_cliente(a2["abono_id"])
    revisar(casi(r2["deuda_pendiente"], 0, 0.01), f"recibo 2: abona 7.000 y no queda nada ({r2['deuda_pendiente']})")
    # el primer recibo, reimpreso despues, sigue diciendo lo que era cierto ese dia
    r1b = rc.datos_abono_cliente(a1["abono_id"])
    revisar(casi(r1b["deuda_pendiente"], 7000, 0.01), f"reimprimir el recibo 1 despues sigue diciendo 7.000 ({r1b['deuda_pendiente']})")
    revisar(r1["consecutivo"] == r1b["consecutivo"], "y con el mismo numero")


ESCENARIOS = {
    "k3": ("K3  Saldo del recibo de abono vs cartera", escenario_k3),
}

if __name__ == "__main__":
    arnes.ejecutar(__file__, ESCENARIOS, "COHERENCIA - la misma cifra por todos los caminos")
