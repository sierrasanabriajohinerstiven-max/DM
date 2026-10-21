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


# ============================================================ K1
def escenario_k1():
    """El 'pendiente' de una factura baja cuando el cliente abona, y coincide con la cartera."""
    c = _preparar()
    dc = c["dc"]
    v = _vender(c, "Ana", 10, 4000)            # debe 6.000
    n = v["consecutivo"]
    revisar(casi(_pendiente_factura(c, n), 6000, 0.01), f"al vender: pendiente 6.000 ({_pendiente_factura(c, n)})")

    dc.registrar_abono_general(c["cli"]["Ana"], 2500)
    cartera = dc.listar_deudores()[0]["monto"]
    revisar(casi(cartera, 3500, 0.01), f"tras abonar 2.500 la cartera dice 3.500 ({cartera})")
    revisar(casi(_pendiente_factura(c, n), 3500, 0.01),
            f"y el listado de facturas tambien dice 3.500 ({_pendiente_factura(c, n)})")

    dc.registrar_abono_general(c["cli"]["Ana"], 3500)
    revisar(dc.listar_deudores() == [], "tras saldar, la cartera queda vacia")
    revisar(_pendiente_factura(c, n) == 0, f"y la factura ya no figura con saldo ({_pendiente_factura(c, n)})")


# ============================================================ K2
def escenario_k2():
    """Deuda total, facturado y recaudado: todos los caminos dan el mismo numero."""
    c = _preparar()
    dc, rc, dash = c["dc"], c["rc"], c["dash"]
    _vender(c, "Ana", 10, 10000)               # contado 10.000
    _vender(c, "Ana", 20, 5000)                # credito 20.000, pago 5.000 -> debe 15.000
    _vender(c, "Beto", 8, 0)                   # credito 8.000, debe 8.000
    _vender(c, "Cami", 12, 12000, 0)           # contado 12.000
    _vender(c, None, 3, 1500, 1500)            # mostrador mixto 3.000
    dc.registrar_abono_general(c["cli"]["Ana"], 3000)   # Ana debe 12.000
    dc.registrar_abono_general(c["cli"]["Beto"], 8000)  # Beto salda

    # --- lo que se debe, por todos los caminos
    deudores = dc.listar_deudores()
    por_cartera = sum(d["monto"] for d in deudores)
    por_dashboard = dash.resumen()["deudas_pendientes"]["monto"]
    por_listado = dc.datos_listado_deudores()["total_cartera"]
    por_cliente = sum(g["monto"] for d in deudores for g in dc.listar_deudas_por_cliente(d["id"]))
    por_facturas = sum(f["pendiente"] for f in rc.listar({"tipo": "venta"}))
    for nombre, valor in (("dashboard", por_dashboard), ("listado de cartera impreso", por_listado),
                          ("suma por cliente", por_cliente), ("listado de facturas", por_facturas)):
        revisar(casi(valor, por_cartera, 0.01), f"deuda total segun {nombre} = cartera ({valor} vs {por_cartera})")
    revisar(casi(por_cartera, 12000, 0.01), f"y es la esperada: 12.000 ({por_cartera})")

    # --- lo facturado y lo recaudado del mes
    facturas = rc.listar({"tipo": "venta"})
    facturado = sum(f["total"] for f in facturas)
    resumen = dash.resumen()
    revisar(casi(resumen["ventas_mes"]["monto"], facturado, 0.01) and casi(facturado, 53000, 0.01),
            f"facturado del mes: dashboard = listado = 53.000 ({resumen['ventas_mes']['monto']} / {facturado})")
    # Los abonos se leen de su tabla: su recibo solo existe cuando se imprime.
    from database.db import SessionLocal
    from models.abono_cliente import AbonoCliente
    with SessionLocal() as s:
        abonos = sum(a.monto for a in s.query(AbonoCliente).all())
    recibido_al_vender = sum(f["recibido"] for f in facturas)
    revisar(casi(resumen["dinero_recaudado_mes"], recibido_al_vender + abonos, 0.01),
            f"recaudado del mes = lo cobrado al vender + los abonos ({resumen['dinero_recaudado_mes']} vs {recibido_al_vender + abonos})")

    # --- conservacion: facturado = recibido + abonado + pendiente
    revisar(casi(facturado, recibido_al_vender + abonos + por_cartera, 0.01),
            f"conservacion: facturado = recibido + abonos + pendiente ({facturado} vs {recibido_al_vender + abonos + por_cartera})")
    revisar(c["vc"].historial_cliente(c["cli"]["Ana"])[0]["total"] in (10000, 20000), "el historial del cliente trae los totales de cada factura")
    total_historial = sum(h["total"] for n in c["cli"].values() for h in c["vc"].historial_cliente(n))
    mostrador = sum(f["total"] for f in facturas if f["contraparte"] == "Cliente de mostrador")
    revisar(casi(total_historial + mostrador, facturado, 0.01), "la suma de los historiales por cliente (+ mostrador) = lo facturado")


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
    "k1": ("K1  Pendiente de la factura vs cartera", escenario_k1),
    "k2": ("K2  Deuda, facturado y recaudado por todos los caminos", escenario_k2),
    "k3": ("K3  Saldo del recibo de abono vs cartera", escenario_k3),
}

if __name__ == "__main__":
    arnes.ejecutar(__file__, ESCENARIOS, "COHERENCIA - la misma cifra por todos los caminos")
