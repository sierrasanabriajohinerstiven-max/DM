"""Entradas invalidas y limites: lo que un controller debe rechazar con un mensaje
claro y SIN dejar nada a medias.

    venv\\Scripts\\python tests\\validacion.py

Los valores raros (NaN, infinito, negativos, montos absurdos, ids que no existen)
no los produce la interfaz normal, pero si un import, un script o un bug futuro:
un NaN que se cuela en el stock o en un saldo lo envenena todo lo que lo toque.
"""
from __future__ import annotations



import _arnes as arnes
from _arnes import arrancar_base, casi, revisar

NAN, INF = float("nan"), float("inf")


def _con_mensaje(r) -> bool:
    """Rechazado con un mensaje legible y sin excepcion."""
    return r.get("ok") is False and bool(r.get("error")) and not r.get("excepcion")


class _Seguro:
    """Envuelve un controller: una excepcion no atrapada se convierte en un
    resultado {"ok": False, "excepcion": ...} para que la prueba la cuente como
    fallo y siga con los demas casos, en vez de abortar el escenario."""

    def __init__(self, objeto):
        self._o = objeto

    def __getattr__(self, nombre):
        atributo = getattr(self._o, nombre)
        if not callable(atributo):
            return atributo

        def llamar(*args, **kwargs):
            try:
                return atributo(*args, **kwargs)
            except Exception as e:  # noqa: BLE001
                return {"ok": False, "excepcion": f"{type(e).__name__}: {str(e)[:80]}"}

        return llamar


def _preparar_base():
    """Un producto con stock, un cliente y los controllers. Devuelve todo en un dict."""
    arrancar_base()
    from controllers.caja_controller import CajaController
    from controllers.cliente_controller import ClienteController
    from controllers.deuda_controller import DeudaController
    from controllers.inventario_controller import InventarioController
    from controllers.producto_controller import ProductoController
    from controllers.venta_controller import VentaController

    pc, cc = ProductoController(), ClienteController()
    pc.crear("ARZ", "Arroz", 3800, 100, "libra", 10, None, None, [])
    prod = pc.listar_dict()[0]
    cli = cc.crear({"nombre": "Cliente", "telefono": "3000000000"})["id"]
    return {
        "pc": _Seguro(pc), "cc": _Seguro(cc), "vc": _Seguro(VentaController()),
        "dc": _Seguro(DeudaController()), "ic": _Seguro(InventarioController()),
        "cj": _Seguro(CajaController()),
        "prod": prod, "pid": prod["id"], "cli": cli,
    }


def _preparar():
    c = _preparar_base()
    _fijar()
    return c


def _estado():
    """Fotografia de lo que una operacion rechazada no puede haber tocado."""
    from database.db import SessionLocal
    from models.abono_cliente import AbonoCliente
    from models.apunte_caja import ApunteCaja
    from models.deuda import Deuda
    from models.movimiento_inventario import MovimientoInventario
    from models.producto import Producto
    from models.recibo import Recibo
    from models.venta import Venta, VentaDetalle

    with SessionLocal() as s:
        return {
            "stock": [p.stock for p in s.query(Producto).order_by(Producto.id)],
            "ventas": s.query(Venta).count(),
            "detalles": s.query(VentaDetalle).count(),
            "deudas": s.query(Deuda).count(),
            "movs": s.query(MovimientoInventario).count(),
            "recibos": s.query(Recibo).count(),
            "abonos": s.query(AbonoCliente).count(),
            "caja": s.query(ApunteCaja).count(),
        }


def _item(pid, cantidad=1, precio=3800, factor=1):
    return {"producto_id": pid, "cantidad": cantidad, "precio_unitario": precio,
            "factor_presentacion": factor}


_REF: dict = {}


def _fijar() -> None:
    """Toma como referencia el estado actual (tras preparar datos o tras una
    operacion que SI debia cambiar algo)."""
    _REF["estado"] = _estado()


def _rechaza(resultado, _ignorado, detalle):
    """La operacion fallo con mensaje y no cambio nada respecto al estado de
    referencia. La referencia avanza despues de cada caso, para que un fallo no
    contamine a los siguientes."""
    antes = _REF["estado"]
    despues = _estado()
    _REF["estado"] = despues
    excepcion = resultado.get("excepcion") if isinstance(resultado, dict) else None
    revisar(
        isinstance(resultado, dict) and resultado.get("ok") is False
        and bool(resultado.get("error")) and not excepcion,
        f"{detalle}: se rechaza con mensaje" + (f" [EXCEPCION {excepcion}]" if excepcion else ""),
    )
    revisar(antes == despues, f"{detalle}: no deja nada a medias")


# ============================================================ V1 ventas
def escenario_v1():
    """Ventas con numeros invalidos o referencias que no existen."""
    c = _preparar()
    vc, pid, cli = c["vc"], c["pid"], c["cli"]
    antes = _estado()

    casos = {
        "cantidad NaN": ([_item(pid, cantidad=NAN)], 0, 0),
        "cantidad infinita": ([_item(pid, cantidad=INF)], 0, 0),
        "cantidad cero": ([_item(pid, cantidad=0)], 0, 0),
        "cantidad negativa": ([_item(pid, cantidad=-2)], 0, 0),
        "precio NaN": ([_item(pid, precio=NAN)], 0, 0),
        "precio infinito": ([_item(pid, precio=INF)], 0, 0),
        "precio negativo": ([_item(pid, precio=-3800)], 0, 0),
        "factor de presentacion cero": ([_item(pid, factor=0)], 0, 0),
        "factor negativo": ([_item(pid, factor=-24)], 0, 0),
        "factor NaN": ([_item(pid, factor=NAN)], 0, 0),
        "monto efectivo NaN": ([_item(pid)], NAN, 0),
        "monto electronico infinito": ([_item(pid)], 0, INF),
        "monto absurdo (1e15)": ([_item(pid, precio=1e15)], 0, 0),
        "producto inexistente": ([_item(99999)], 0, 0),
        "linea sin producto_id": ([{"cantidad": 1, "precio_unitario": 10}], 0, 0),
        "linea con cantidad en texto": ([_item(pid, cantidad="abc")], 0, 0),
    }
    for nombre, (items, efectivo, electronico) in casos.items():
        r = vc.crear_venta_directa(cli, efectivo, electronico, items)
        _rechaza(r, antes, f"venta con {nombre}")

    r = vc.crear_venta_directa(99999, 0, 0, [_item(pid)])
    _rechaza(r, antes, "venta a un cliente que no existe")

    r = vc.crear_venta_directa(cli, 0, 0, [])
    _rechaza(r, antes, "venta sin productos")

    r = vc.crear_venta_directa(cli, 0, 0, [_item(pid)], fecha_iso="no es una fecha")
    _rechaza(r, antes, "venta con fecha ilegible")

    r = vc.crear_venta_directa(cli, 99999999, 0, [_item(pid)])
    _rechaza(r, antes, "pago mayor al total")

    r = vc.crear_venta_directa(cli, 0, 0, [_item(pid, cantidad=101)])
    _rechaza(r, antes, "mas cantidad de la que hay en stock")

    # Y una venta valida inmediatamente despues sigue funcionando.
    ok = vc.crear_venta_directa(cli, 3800, 0, [_item(pid)])
    revisar(ok.get("ok"), f"tras los rechazos, una venta valida se registra ({ok.get('error', '')})")


# ============================================================ V2 inventario
def escenario_v2():
    """Entradas y ajustes de inventario con numeros invalidos."""
    c = _preparar()
    ic, pid = c["ic"], c["pid"]
    antes = _estado()

    for nombre, valor in (("NaN", NAN), ("infinito", INF), ("cero", 0), ("negativo", -5),
                          ("enorme (1e15)", 1e15), ("texto", "abc")):
        _rechaza(ic.registrar_produccion(pid, valor, "x"), antes, f"entrada con cantidad {nombre}")

    for nombre, valor in (("NaN", NAN), ("infinito", INF), ("negativo", -1),
                          ("enorme (1e15)", 1e15), ("texto", "abc")):
        _rechaza(ic.registrar_ajuste(pid, valor, "conteo"), antes, f"ajuste a stock {nombre}")

    _rechaza(ic.registrar_ajuste(pid, 50, "   "), antes, "ajuste sin motivo")
    _rechaza(ic.registrar_ajuste(pid, 100, "igual"), antes, "ajuste al mismo stock")
    _rechaza(ic.registrar_produccion(99999, 5, "x"), antes, "entrada a un producto inexistente")
    _rechaza(ic.registrar_ajuste(99999, 5, "x"), antes, "ajuste a un producto inexistente")

    ok = ic.registrar_produccion(pid, 5, "compra")
    revisar(ok.get("ok") and casi(ok["stock"], 105, 0.001), "una entrada valida suma al stock")
    revisar(ic.verificar_cuadre() == [], "el cuadre sigue limpio")


# ============================================================ V3 productos
def escenario_v3():
    """Alta y edicion de productos con datos invalidos."""
    c = _preparar()
    pc, pid = c["pc"], c["pid"]
    antes = _estado()

    _rechaza(pc.crear("X1", "", 100, 0, "unidad"), antes, "producto sin nombre")
    _rechaza(pc.crear("X1", "Con precio NaN", NAN, 0, "unidad"), antes, "producto con precio NaN")
    _rechaza(pc.crear("X1", "Con precio inf", INF, 0, "unidad"), antes, "producto con precio infinito")
    _rechaza(pc.crear("X1", "Con precio neg", -1, 0, "unidad"), antes, "producto con precio negativo")
    _rechaza(pc.crear("X1", "Stock NaN", 100, NAN, "unidad"), antes, "producto con stock inicial NaN")
    _rechaza(pc.crear("X1", "Stock inf", 100, INF, "unidad"), antes, "producto con stock inicial infinito")
    _rechaza(pc.crear("X1", "Minimo NaN", 100, 0, "unidad", NAN), antes, "producto con stock minimo NaN")
    _rechaza(pc.crear("X1", "Pres mala", 100, 0, "unidad", 10, None, None,
                      [{"nombre": "Caja", "factor": NAN, "precio": 10}]),
             antes, "presentacion con factor NaN")
    _rechaza(pc.crear("X1", "Pres neg", 100, 0, "unidad", 10, None, None,
                      [{"nombre": "Caja", "factor": 24, "precio": -10}]),
             antes, "presentacion con precio negativo")
    _rechaza(pc.crear("ARZ", "Codigo repetido", 100, 0, "unidad"), antes, "codigo interno repetido")
    _rechaza(pc.crear("ARZ", "Codigo repetido (otra caja)", 100, 0, "unidad"), antes,
             "codigo interno repetido con otra capitalizacion no pasa")

    pc.crear("B1", "Con barras", 100, 0, "unidad", 10, None, "7701234567890", [])
    _fijar()
    antes2 = _estado()
    _rechaza(pc.crear("B2", "Barras repetido", 100, 0, "unidad", 10, None, "7701234567890", []),
             antes2, "codigo de barras repetido")

    _rechaza(pc.editar(99999, "Z", "No existe", 100, "unidad"), antes2, "editar producto inexistente")
    _rechaza(pc.editar(pid, "ARZ", "Arroz", NAN, "unidad"), antes2, "editar con precio NaN")
    _rechaza(pc.editar(pid, "ARZ", "Arroz", -5, "unidad"), antes2, "editar con precio negativo")
    _rechaza(pc.editar(pid, "ARZ", "Arroz", 100, "unidad", INF), antes2, "editar con stock minimo infinito")

    # Producto vendido no se puede borrar y el rechazo no toca nada.
    c["vc"].crear_venta_directa(c["cli"], 3800, 0, [_item(pid)])
    _fijar()
    antes3 = _estado()
    r = pc.eliminar(pid)
    revisar(r.get("ok") is False and r.get("error"), "no se puede borrar un producto ya vendido")
    revisar(antes3 == _estado(), "el rechazo del borrado no cambia nada")
    revisar(pc.eliminar(99999).get("ok") is True, "borrar un producto inexistente es inocuo")


# ============================================================ V4 caja
def escenario_v4():
    """Apuntes de caja invalidos."""
    c = _preparar()
    cj = c["cj"]
    antes = _estado()

    for nombre, monto in (("NaN", NAN), ("infinito", INF), ("cero", 0), ("negativo", -1),
                          ("enorme (1e15)", 1e15), ("texto", "abc"), ("None", None)):
        _rechaza(cj.registrar("entra", monto, "x"), antes, f"apunte con monto {nombre}")
    _rechaza(cj.registrar("otro", 100, "x"), antes, "apunte con tipo invalido")
    _rechaza(cj.registrar("entra", 100, "   "), antes, "apunte sin concepto")
    _rechaza(cj.registrar("entra", 100, "x", None, "ayer"), antes, "apunte con fecha ilegible")
    _rechaza(cj.editar(99999, "entra", NAN, "x"), antes, "editar apunte con monto NaN")

    ok = cj.registrar("entra", 100, "venta suelta")
    revisar(ok.get("ok") and cj.resumen()["saldo"] == 100, "un apunte valido suma al saldo")
    revisar(cj.eliminar(99999).get("ok") is False, "borrar un apunte inexistente avisa")


# ============================================================ V5 abonos
def escenario_v5():
    """Abonos invalidos, repetidos y contra deudas que no existen."""
    c = _preparar()
    vc, dc, pid, cli = c["vc"], c["dc"], c["pid"], c["cli"]
    vc.crear_venta_directa(cli, 0, 0, [_item(pid, cantidad=2)])    # debe 7.600
    grupo = dc.listar_deudas_por_cliente(cli)[0]
    _fijar()
    antes = _estado()

    for nombre, monto in (("NaN", NAN), ("infinito", INF), ("cero", 0), ("negativo", -5),
                          ("texto", "abc")):
        _rechaza(dc.registrar_abono(cli, grupo["id"], monto), antes, f"abono con monto {nombre}")
        _rechaza(dc.registrar_abono_general(cli, monto), antes, f"abono general con monto {nombre}")

    _rechaza(dc.registrar_abono(cli, "venta-abc", 100), antes, "abono a un grupo ilegible")
    _rechaza(dc.registrar_abono(cli, "otra-cosa", 100), antes, "abono a un grupo desconocido")
    _rechaza(dc.registrar_abono(cli, "venta-99999", 100), antes, "abono a una venta que no existe")
    _rechaza(dc.registrar_abono(99999, grupo["id"], 100), antes, "abono de un cliente que no existe")
    _rechaza(dc.registrar_abono_general(99999, 100), antes, "abono general de un cliente que no existe")
    _rechaza(dc.registrar_abono(cli, grupo["id"], 7601), antes, "abono mayor a la deuda")
    _rechaza(dc.registrar_abono_general(cli, 7601), antes, "abono general mayor a la deuda")

    # Abono repetido por accidente (doble clic): el segundo no puede pasar de lo pendiente.
    r1 = dc.registrar_abono(cli, grupo["id"], 7600)
    revisar(r1.get("ok"), "el abono exacto salda la deuda")
    _fijar()
    antes2 = _estado()
    r2 = dc.registrar_abono(cli, grupo["id"], 7600)
    _rechaza(r2, antes2, "el mismo abono repetido (la deuda ya esta saldada)")
    revisar(dc.listar_deudores() == [], "ya no hay deudores")


# ============================================================ V6 clientes
def escenario_v6():
    """Clientes: duplicados, vacios y borrados con historial."""
    c = _preparar()
    cc, vc, pid = c["cc"], c["vc"], c["pid"]

    r = cc.crear({"nombre": "A", "telefono": "300", "identificacion": "123"})
    revisar(r.get("ok"), "cliente con documento se crea")
    antes = _estado()
    r = cc.crear({"nombre": "B", "telefono": "301", "identificacion": "123"})
    revisar(r.get("ok") is False and "123" in r.get("error", ""), "documento repetido se rechaza")
    revisar(cc.crear({"nombre": "  ", "telefono": "301"}).get("ok") is False, "nombre vacio se rechaza")
    revisar(cc.crear({"nombre": "C", "telefono": ""}).get("ok") is False, "telefono vacio se rechaza")
    revisar(cc.crear({"nombre": "C", "telefono": "1", "es_reparto": True}).get("ok") is False,
            "reparto sin direccion se rechaza")
    revisar(_con_mensaje(cc.crear({"nombre": "C", "telefono": "1", "tipo": "marciano"})),
            "tipo de cliente invalido se rechaza sin excepcion")
    revisar(_con_mensaje(cc.crear({"nombre": "C", "telefono": "1", "tipo_documento": "XX"})),
            "tipo de documento invalido se rechaza sin excepcion")
    revisar(cc.editar(99999, {"nombre": "Z", "telefono": "1"}).get("ok") is False,
            "editar un cliente inexistente avisa")
    revisar(antes == _estado(), "los rechazos no cambian la base")

    a = cc.crear({"nombre": "Con historial", "telefono": "302"})["id"]
    vc.crear_venta_directa(a, 0, 0, [_item(pid)])
    r = cc.eliminar(a)
    revisar(r.get("ok") is False and r.get("detalles"), "no se borra un cliente con deuda y ventas")
    revisar(cc.eliminar(99999).get("ok") is True, "borrar un cliente inexistente es inocuo")


# ============================================================ V7
def escenario_v7():
    """Pedidos: datos invalidos y ids que no existen."""
    arrancar_base()
    from controllers.pedido_controller import PedidoController

    pe = _Seguro(PedidoController())
    _fijar()
    antes = _estado()
    for nombre, args in (("tipo invalido", ("raro", "Proveedor", "arroz")),
                         ("sin destinatario", ("negocio", "  ", "arroz")),
                         ("sin detalle", ("negocio", "Proveedor", " ")),
                         ("fecha limite ilegible", ("negocio", "Proveedor", "arroz", "mañana")),
                         ("fecha imposible", ("negocio", "Proveedor", "arroz", "2026-02-30"))):
        r = pe.crear(*args)
        revisar(isinstance(r, dict) and r.get("ok") is False and bool(r.get("error")) and not r.get("excepcion"),
                f"pedido con {nombre}: se rechaza con mensaje ({str(r)[:80]})")
    revisar(pe.listar() == [], "y no se guardo ninguno")
    ok = pe.crear("tienda", "Tienda Don Juan", "2 canastillas de gaseosa", "2026-12-01", "urgente")
    revisar(ok.get("ok") and pe.obtener(ok["id"])["fecha_limite"] == "2026-12-01", "uno valido se guarda con su fecha")
    revisar(pe.editar(99999, "negocio", "X", "Y").get("ok") is False, "editar uno que no existe avisa")
    revisar(pe.marcar(99999, True).get("ok") is False, "marcar uno que no existe avisa")
    revisar(pe.eliminar(99999).get("ok") is False, "eliminar uno que no existe avisa")
    revisar(pe.editar(ok["id"], "tienda", "Tienda Don Juan", "x", "no-es-fecha").get("ok") is False
            and pe.obtener(ok["id"])["fecha_limite"] == "2026-12-01", "editar con fecha ilegible falla sin borrar la fecha que tenia")
    revisar(pe.marcar(ok["id"], True).get("ok") and pe.resumen()["pendientes"] == 0, "marcar como listo lo saca de pendientes")
    revisar(pe.marcar(ok["id"], False).get("ok") and pe.resumen()["pendientes"] == 1, "y se puede volver a poner pendiente")
    revisar(antes["caja"] == _estado()["caja"], "los pedidos no tocan la caja ni el inventario")


ESCENARIOS = {
    "v1": ("V1  Ventas con datos invalidos", escenario_v1),
    "v2": ("V2  Inventario con datos invalidos", escenario_v2),
    "v3": ("V3  Productos con datos invalidos", escenario_v3),
    "v4": ("V4  Caja con datos invalidos", escenario_v4),
    "v5": ("V5  Abonos invalidos y repetidos", escenario_v5),
    "v6": ("V6  Clientes: duplicados y borrados", escenario_v6),
    "v7": ("V7  Pedidos: datos invalidos", escenario_v7),
}

if __name__ == "__main__":
    arnes.ejecutar(__file__, ESCENARIOS, "VALIDACION - entradas invalidas y limites")
