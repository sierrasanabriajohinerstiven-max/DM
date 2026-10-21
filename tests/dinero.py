"""Dinero con decimales: ninguna cifra se desvia ni dos pantallas dicen cosas distintas.

    venv\\Scripts\\python tests\\dinero.py

Una secuencia aleatoria (con semilla fija, asi que es reproducible) de ventas con precios
y cantidades incomodos, pagos parciales, abonos y devoluciones. Tras CADA paso se
comprueba que lo que se debe es lo mismo por todos los caminos y que el dinero se conserva.
"""
from __future__ import annotations

import random

import _arnes as arnes
from _arnes import arrancar_base, revisar


def _estado_global(c):
    """Todas las formas de preguntar cuanto se debe, y el balance."""
    from database.db import SessionLocal
    from models.deuda import Deuda, EstadoDeuda

    cartera = round(sum(d["monto"] for d in c["dc"].listar_deudores()), 2)
    dashboard = c["dash"].resumen()["deudas_pendientes"]["monto"]
    facturas = round(sum(f["pendiente"] for f in c["rc"].listar({"tipo": "venta"})), 2)
    conc = c["cj"].conciliacion()
    with SessionLocal() as s:
        malas = [d.id for d in s.query(Deuda).all()
                 if d.monto_pendiente < -0.01
                 or (d.estado == EstadoDeuda.PENDIENTE) != (d.monto_pendiente > 0.01)]
    balance = conc["facturado"] - conc["devuelto"] - (
        conc["cobrado_al_vender"]["total"] + conc["abonos"] - conc["reembolsos"] + conc["pendiente_total"])
    return {"cartera": cartera, "dashboard": dashboard, "facturas": facturas, "balance": round(balance, 4), "malas": malas,
            "pendiente_conc": conc["pendiente_total"]}


# ============================================================ P1
def escenario_p1():
    """500 operaciones aleatorias: las fuentes coinciden y el dinero se conserva (al peso)."""
    arrancar_base()
    from controllers.caja_controller import CajaController
    from controllers.cliente_controller import ClienteController
    from controllers.dashboard_controller import DashboardController
    from controllers.deuda_controller import DeudaController
    from controllers.devolucion_controller import DevolucionController
    from controllers.inventario_controller import InventarioController
    from controllers.producto_controller import ProductoController
    from controllers.recibo_controller import ReciboController
    from controllers.venta_controller import VentaController

    rnd = random.Random(20261021)
    pc, cc = ProductoController(), ClienteController()
    for i in range(8):
        pc.crear(f"P{i}", f"Producto {i}", rnd.choice([333, 777, 1250, 2999, 3333, 4750, 12345]), 100000, "unidad", 1, None, None, [])
    prods = pc.listar_dict()
    clientes = [cc.crear({"nombre": f"Cli {i}", "telefono": "300"})["id"] for i in range(6)]
    c = {"vc": VentaController(), "dc": DeudaController(), "dv": DevolucionController(), "rc": ReciboController(),
         "dash": DashboardController(), "cj": CajaController()}

    peor = {"desfase": 0.0, "paso": None}
    fallos = []
    ventas = []
    for paso in range(500):
        op = rnd.random()
        if op < 0.45 or not ventas:
            lineas = []
            for _ in range(rnd.randint(1, 5)):
                p = rnd.choice(prods)
                lineas.append({"producto_id": p["id"], "cantidad": rnd.choice([1, 2, 3, 5, 7, 11, 24]),
                               "precio_unitario": rnd.choice([p["precio"], p["precio"] - 1, p["precio"] + 7, 999, 1500]),
                               "factor_presentacion": 1})
            total = sum(x["cantidad"] * x["precio_unitario"] for x in lineas)
            pago = rnd.choice([0, total, total // 3, total // 7, rnd.randint(0, int(total))])
            efectivo = rnd.randint(0, int(pago))
            r = c["vc"].crear_venta_directa(rnd.choice(clientes), efectivo, pago - efectivo, lineas)
            if r.get("ok"):
                ventas.append(r["venta_id"])
                # lo que queda debiendo tiene que ser EXACTAMENTE total - pagado
                debe = round(sum(d.monto_pendiente for d in __import__("database.db", fromlist=["x"]).SessionLocal().query(
                    __import__("models.deuda", fromlist=["x"]).Deuda).filter_by(venta_id=r["venta_id"])), 2)
                if abs(debe - (total - pago)) > 0.005:
                    fallos.append(f"paso {paso}: venta {r['consecutivo']} total {total} pagado {pago}: la deuda quedo en {debe}, debia ser {total - pago}")
        elif op < 0.75:
            deudores = c["dc"].listar_deudores()
            if deudores:
                d = rnd.choice(deudores)
                monto = rnd.choice([d["monto"], round(d["monto"] / 3, 2), round(d["monto"] / 7), 1, 100])
                if 0 < monto <= d["monto"]:
                    c["dc"].registrar_abono_general(d["id"], monto)
        else:
            venta_id = rnd.choice(ventas)
            info = c["dv"].disponible(venta_id)
            libres = [ln for ln in info["lineas"] if ln["disponible"] > 0]
            if libres:
                ln = rnd.choice(libres)
                c["dv"].devolver(venta_id, [{"venta_detalle_id": ln["venta_detalle_id"],
                                             "cantidad": rnd.randint(1, int(ln["disponible"]))}], "prueba",
                                 reingresa_stock=rnd.random() < 0.8)
        e = _estado_global(c)
        desfase = max(abs(e["cartera"] - e["dashboard"]), abs(e["cartera"] - e["facturas"]),
                      abs(e["cartera"] - e["pendiente_conc"]), abs(e["balance"]))
        if desfase > peor["desfase"]:
            peor = {"desfase": desfase, "paso": paso}
        if desfase > 0.011 or e["malas"]:
            fallos.append(f"paso {paso}: {e}")
            break

    revisar(not fallos, f"en 500 pasos: ninguna fuente se separa ni se pierde dinero ({fallos[:3]})")
    revisar(peor["desfase"] <= 0.011, f"el peor desfase entre fuentes fue {peor['desfase']:.4f} pesos (paso {peor['paso']})")
    revisar(InventarioController().verificar_cuadre() == [], "y el inventario sigue cuadrando con su libro de movimientos")


# ============================================================ P2
def escenario_p2():
    """repartir_proporcional: las partes suman exactamente el total, en proporcion y sin negativos."""
    from utils.numeros import repartir_proporcional

    revisar(repartir_proporcional(21500, [57600, 3900]) == [20137.0, 1363.0], "el ejemplo del negocio: 21.500 entre 57.600 y 3.900 = 20.137 y 1.363")
    revisar(sum(repartir_proporcional(20994, [9999, 14494])) == 20994.0, "20.994 entre 9.999 y 14.494 suma exactamente 20.994")
    revisar(repartir_proporcional(0, [1, 2]) == [0.0, 0.0] and repartir_proporcional(100, []) == [], "total 0 o sin partes")
    revisar(repartir_proporcional(100, [0, 0]) == [0.0, 0.0], "si todas las partes valen 0 no hay nada que repartir (sin dividir por cero)")
    revisar(repartir_proporcional(7, [0, 5]) == [0.0, 7.0], "una parte de valor 0 no recibe nada")
    revisar(repartir_proporcional(1, [1, 1, 1]) .count(1.0) == 1 and sum(repartir_proporcional(1, [1, 1, 1])) == 1.0, "1 peso entre 3 partes iguales: solo una lo recibe")
    # propiedades sobre muchos casos aleatorios
    rnd = random.Random(7)
    malos = []
    for _ in range(20000):
        pesos = [rnd.choice([0, 1, 3, 777, 3333, 9999, 123456]) * rnd.randint(1, 24) for _ in range(rnd.randint(1, 8))]
        if sum(pesos) == 0:
            continue
        total = rnd.randint(0, sum(pesos))
        partes = repartir_proporcional(total, pesos)
        ideal = [total * p / sum(pesos) for p in pesos]
        if (abs(sum(partes) - total) > 1e-6 or any(p < 0 for p in partes)
                or any(abs(a - b) >= 1.0 for a, b in zip(partes, ideal, strict=True))
                or any(pesos[i] == 0 and partes[i] != 0 for i in range(len(pesos)))):
            malos.append((total, pesos, partes))
    revisar(not malos, f"20.000 casos aleatorios: suma exacta, sin negativos, a menos de 1 peso de lo ideal ({malos[:1]})")
    # con centavos
    partes = repartir_proporcional(100.5, [1, 1, 1])
    revisar(abs(sum(partes) - 100.5) < 1e-9, f"un total con centavos tambien suma exacto ({partes})")


ESCENARIOS = {
    "p1": ("P1  500 operaciones aleatorias: fuentes iguales y dinero conservado", escenario_p1),
    "p2": ("P2  Reparto proporcional exacto", escenario_p2),
}

if __name__ == "__main__":
    arnes.ejecutar(__file__, ESCENARIOS, "DINERO - decimales, redondeos y conservacion")
