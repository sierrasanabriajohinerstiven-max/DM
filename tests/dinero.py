"""Dinero con decimales: ninguna cifra se desvia ni dos pantallas dicen cosas distintas.

    venv\\Scripts\\python tests\\dinero.py

Una secuencia aleatoria (con semilla fija, asi que es reproducible) de ventas con precios
y cantidades incomodos, pagos parciales, abonos y devoluciones. Tras CADA paso se
comprueba que lo que se debe es lo mismo por todos los caminos y que el dinero se conserva.
"""
from __future__ import annotations

import random

import _arnes as arnes
from _arnes import arrancar_base, casi, revisar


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
                or any(abs(a - b) >= 1.0 for a, b in zip(partes, ideal))
                or any(pesos[i] == 0 and partes[i] != 0 for i in range(len(pesos)))):
            malos.append((total, pesos, partes))
    revisar(not malos, f"20.000 casos aleatorios: suma exacta, sin negativos, a menos de 1 peso de lo ideal ({malos[:1]})")
    # con centavos
    partes = repartir_proporcional(100.5, [1, 1, 1])
    revisar(abs(sum(partes) - 100.5) < 1e-9, f"un total con centavos tambien suma exacto ({partes})")


ESCENARIOS = {
    "p2": ("P2  Reparto proporcional exacto", escenario_p2),
}

if __name__ == "__main__":
    arnes.ejecutar(__file__, ESCENARIOS, "DINERO - decimales, redondeos y conservacion")
