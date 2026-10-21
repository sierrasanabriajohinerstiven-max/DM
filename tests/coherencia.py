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


# ============================================================ K4
def escenario_k4():
    """El plazo de 15 dias: desde cuando esta vencida una deuda, bloqueo y semaforo, dia por dia."""
    from datetime import date, timedelta

    from controllers.cliente_controller import ClienteController
    from controllers.deuda_controller import _estado_plazo
    from database.db import SessionLocal
    from models.deuda import Deuda

    c = _preparar()
    # cinco clientes, cada uno con una deuda de una edad distinta
    edades = {"Ana": 14, "Beto": 15, "Cami": 16, "Dora": 0, "Eli": 30}
    for nombre in edades:
        if nombre not in c["cli"]:
            c["cli"][nombre] = ClienteController().crear({"nombre": nombre, "telefono": "1"})["id"]
        _vender(c, nombre, 1, 0)
    with SessionLocal() as s:
        for nombre, dias in edades.items():
            for d in s.query(Deuda).filter(Deuda.cliente_id == c["cli"][nombre]):
                d.fecha = date.today() - timedelta(days=dias)
        s.commit()

    def bloqueado(nombre) -> bool:
        r = c["vc"].crear_venta_directa(c["cli"][nombre], 1000, 0,
                                        [{"producto_id": c["pid"], "cantidad": 1, "precio_unitario": 1000, "factor_presentacion": 1}])
        return r.get("ok") is False and "mora" in r.get("error", "")

    revisar(not bloqueado("Dora"), "debe desde hoy: no esta bloqueada")
    revisar(not bloqueado("Ana"), "debe hace 14 dias: no esta bloqueada")
    revisar(not bloqueado("Beto"), "debe hace 15 dias (justo el plazo): todavia NO esta bloqueado")
    revisar(bloqueado("Cami"), "debe hace 16 dias: bloqueada")
    revisar(bloqueado("Eli"), "debe hace 30 dias: bloqueada")

    filas = {f["cliente"]: f for f in c["dc"].datos_listado_deudores()["filas"]}
    esperado = {"Dora": (15, "verde"), "Ana": (1, "rojo"), "Beto": (0, "rojo"), "Cami": (-1, "vencida"), "Eli": (-15, "vencida")}
    for nombre, (dias, color) in esperado.items():
        f = filas[nombre]
        revisar(f["dias"] == dias and f["estado"] == color,
                f"{nombre}: quedan {dias} dias y el semaforo dice «{color}» ({f['dias']}, {f['estado']})")
    revisar(filas["Cami"]["bloqueado"] and filas["Eli"]["bloqueado"] and not filas["Beto"]["bloqueado"],
            "y el listado impreso marca como bloqueados a los mismos que el controller")
    cortes = {-1: "vencida", 0: "rojo", 5: "rojo", 6: "naranja", 10: "naranja", 11: "verde", 99: "verde"}
    revisar(all(_estado_plazo(d) == e for d, e in cortes.items()), f"los cortes del semaforo: {cortes}")

    # pagar la deuda vencida desbloquea
    c["dc"].registrar_abono_general(c["cli"]["Cami"], 1000)
    revisar(not bloqueado("Cami"), "al pagar lo vencido, vuelve a poder comprar")


# ============================================================ K5
def escenario_k5():
    """El dashboard en los bordes: medianoche, cambio de mes, dias sin ventas, horas fuera de jornada."""
    from datetime import date, datetime, timedelta

    c = _preparar()
    hoy = date.today()
    inicio_mes = hoy.replace(day=1)
    ultimo_segundo_mes_pasado = datetime.combine(inicio_mes, datetime.min.time()) - timedelta(seconds=1)
    dash = c["dash"]

    def vender_en(momento: datetime, cantidad: int):
        return c["vc"].crear_venta_directa(0, cantidad * 1000, 0, [
            {"producto_id": c["pid"], "cantidad": cantidad, "precio_unitario": 1000, "factor_presentacion": 1}],
            fecha_iso=momento.isoformat())

    vacio = dash.resumen()
    revisar(vacio["ventas_hoy"] == {"cantidad": 0, "monto": 0.0, "unidades": 0} and vacio["ventas_mes"]["monto"] == 0
            and vacio["dinero_recaudado_mes"] == 0, "sin ventas: todo en cero, sin errores")
    revisar(len(vacio["chispa_hoy"]) == 15 and all(p["monto"] == 0 for p in vacio["chispa_hoy"]), "y la linea de hoy son 15 horas en cero")
    revisar(len(dash.ventas_ultimos_dias(7)) == 7 and all(d["monto"] == 0 for d in dash.ventas_ultimos_dias(7)),
            "los ultimos 7 dias salen completos aunque no haya ventas")

    vender_en(ultimo_segundo_mes_pasado, 5)                                              # mes pasado, ultimo segundo
    vender_en(datetime.combine(inicio_mes, datetime.min.time()), 7)                      # este mes, primer segundo
    vender_en(datetime.combine(hoy, datetime.min.time()).replace(hour=5, minute=30), 2)  # antes de abrir
    # (una venta "hoy a las 22:15" solo se puede registrar despues de esa hora: una fecha futura se rechaza)
    r = dash.resumen()
    primer_dia = inicio_mes == hoy                      # si hoy es el dia 1, lo del primer segundo del mes tambien es de hoy
    en_mes = 7 + 2
    en_hoy = 2 + (7 if primer_dia else 0)
    revisar(casi(r["ventas_mes"]["monto"], en_mes * 1000, 0.01),
            f"el mes cuenta desde 00:00:00 del dia 1 y deja fuera el ultimo segundo del mes pasado ({r['ventas_mes']['monto']})")
    revisar(casi(dash.ventas_de_mes(ultimo_segundo_mes_pasado.year, ultimo_segundo_mes_pasado.month)["monto"], 5000, 0.01),
            "y ese segundo cuenta en el mes pasado")
    revisar(casi(r["ventas_hoy"]["monto"], en_hoy * 1000, 0.01), f"hoy suma lo de hoy ({r['ventas_hoy']['monto']})")
    horas = {p["etiqueta"]: p["monto"] for p in r["chispa_hoy"]}
    revisar(casi(horas["6:00"], en_hoy * 1000, 0.01),
            f"lo vendido antes de abrir (5:30) se anota en las 6:00 de la linea de hoy ({horas['6:00']})")
    revisar(casi(sum(horas.values()), en_hoy * 1000, 0.01), "y la linea de horas no pierde ni duplica nada")
    d = dash.ventas_de_dia(hoy.year, hoy.month, hoy.day)
    revisar(casi(d["monto"], r["ventas_hoy"]["monto"], 0.01), "ventas_de_dia(hoy) coincide con el resumen")
    manana = (datetime.now() + timedelta(days=1)).isoformat()
    revisar(c["vc"].crear_venta_directa(0, 1000, 0, [{"producto_id": c["pid"], "cantidad": 1, "precio_unitario": 1000, "factor_presentacion": 1}],
                                         fecha_iso=manana).get("ok") is False, "una venta con fecha de manana se rechaza")
    top = dash.productos_mas_vendidos()
    revisar(len(top) == 1 and top[0]["unidades"] == en_mes, f"el producto mas vendido del mes suma {en_mes} unidades ({top})")


ESCENARIOS = {
    "k1": ("K1  Pendiente de la factura vs cartera", escenario_k1),
    "k2": ("K2  Deuda, facturado y recaudado por todos los caminos", escenario_k2),
    "k3": ("K3  Saldo del recibo de abono vs cartera", escenario_k3),
    "k4": ("K4  Plazo de 15 dias: bloqueo y semaforo", escenario_k4),
    "k5": ("K5  Dashboard en los bordes de fechas", escenario_k5),
}

if __name__ == "__main__":
    arnes.ejecutar(__file__, ESCENARIOS, "COHERENCIA - la misma cifra por todos los caminos")
