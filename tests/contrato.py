"""Los ejemplos numéricos del §3 del plan, como pruebas que corren solas.

Son "el contrato": misma entrada -> mismo resultado. Si un cambio en los
controllers rompe una de estas reglas del negocio, esto lo caza.

    venv\\Scripts\\python tests\\contrato.py

Cada escenario corre en su propio proceso, con una base SQLite nueva y temporal
(no toca la real). Sale con código 0 si todo pasa, 1 si algo falla.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

try:  # que los acentos y símbolos no revienten en la consola de Windows
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001
    pass

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

_FALLOS: list[str] = []


def revisar(condicion: bool, detalle: str) -> None:
    print(f"  {'  ok  ' if condicion else ' FALLA '} {detalle}")
    if not condicion:
        _FALLOS.append(detalle)


def casi(a: float, b: float, tol: float = 1.0) -> bool:
    return abs(float(a) - float(b)) <= tol


def _arrancar_base():
    """Solo en el subproceso: la base ya apunta a la carpeta temporal (por la
    variable de entorno que puso el proceso padre). Devuelve init_db ya corrido."""
    from database.db import init_db

    init_db()


# ========================================================================= 3.1
def escenario_3_1():
    """Gaseosa 400ml, stock 100; canastilla x24 a $28.800. Se venden 2
    canastillas + 3 unidades sueltas a $1.300."""
    _arrancar_base()
    from controllers.producto_controller import ProductoController
    from controllers.venta_controller import VentaController
    from database.db import SessionLocal
    from models.movimiento_inventario import MovimientoInventario, TipoMovimiento
    from models.producto import Producto
    from models.venta import Venta

    pc, vc = ProductoController(), VentaController()
    r = pc.crear("G400", "Gaseosa 400ml", 1300, 100, "unidad", 10, None, None,
                 [{"nombre": "Canastilla", "factor": 24, "precio": 28800, "es_predeterminada": True}])
    revisar(r.get("ok"), "alta del producto con su presentacion")
    prod = pc.listar_dict()[0]
    pres = prod["presentaciones"][0]

    venta = vc.crear_venta_directa(0, 61500, 0, [
        {"producto_id": prod["id"], "cantidad": 2, "precio_unitario": pres["precio"],
         "factor_presentacion": pres["factor"], "presentacion_id": pres["id"],
         "presentacion_nombre": pres["nombre"]},
        {"producto_id": prod["id"], "cantidad": 3, "precio_unitario": 1300, "factor_presentacion": 1},
    ])
    revisar(venta.get("ok"), f"la venta se registra ({venta.get('error', '')})")

    with SessionLocal() as s:
        p = s.get(Producto, prod["id"])
        revisar(casi(p.stock, 49), f"stock queda en 49 (quedo {p.stock:g})")
        v = s.get(Venta, venta["venta_id"])
        revisar(casi(sum(d.cantidad * d.precio_unitario for d in v.detalles), 61500),
                "total de la venta = 61.500")
        revisar(len(v.detalles) == 2, f"2 lineas de detalle (hay {len(v.detalles)})")
        d1 = next(d for d in v.detalles if d.factor_presentacion == 24)
        d2 = next(d for d in v.detalles if d.factor_presentacion == 1)
        revisar(d1.cantidad == 2 and d1.presentacion_nombre == "Canastilla",
                "linea 1: 2 x Canastilla")
        revisar(d2.cantidad == 3 and not d2.presentacion_nombre,
                "linea 2: 3 sueltas, sin nombre de presentacion")
        salidas = sorted(round(m.cantidad) for m in s.query(MovimientoInventario)
                         .filter(MovimientoInventario.tipo == TipoMovimiento.SALIDA_VENTA).all())
        revisar(salidas == [-48, -3] or sorted(salidas) == sorted([-48, -3]),
                f"movimientos de salida -48 y -3 (fueron {salidas})")


# ========================================================================= 3.2
def escenario_3_2():
    """Venta de $61.500. El cliente paga $40.000 en efectivo; el resto queda
    como deuda repartida en proporcion entre las lineas."""
    _arrancar_base()
    from controllers.cliente_controller import ClienteController
    from controllers.producto_controller import ProductoController
    from controllers.venta_controller import VentaController
    from database.db import SessionLocal
    from models.deuda import Deuda
    from models.venta import TipoPago, Venta

    pc, vc, cc = ProductoController(), VentaController(), ClienteController()
    pc.crear("G400", "Gaseosa 400ml", 1300, 100, "unidad", 10, None, None,
             [{"nombre": "Canastilla", "factor": 24, "precio": 28800, "es_predeterminada": True}])
    prod = pc.listar_dict()[0]
    pres = prod["presentaciones"][0]
    cli = cc.crear({"nombre": "Cliente Prueba", "telefono": "3000000000"})
    revisar(cli.get("ok"), f"alta del cliente ({cli.get('error', '')})")

    venta = vc.crear_venta_directa(cli["id"], 40000, 0, [
        {"producto_id": prod["id"], "cantidad": 2, "precio_unitario": pres["precio"],
         "factor_presentacion": pres["factor"], "presentacion_id": pres["id"],
         "presentacion_nombre": pres["nombre"]},
        {"producto_id": prod["id"], "cantidad": 3, "precio_unitario": 1300, "factor_presentacion": 1},
    ])
    revisar(venta.get("ok"), f"la venta a credito se registra ({venta.get('error', '')})")
    if not venta.get("ok"):
        return

    with SessionLocal() as s:
        v = s.get(Venta, venta["venta_id"])
        revisar(v.tipo_pago == TipoPago.CREDITO, "la venta queda como CREDITO")
        revisar(casi(v.monto_efectivo, 40000), "monto_efectivo = 40.000")
        deudas = s.query(Deuda).filter(Deuda.venta_id == v.id).order_by(Deuda.id).all()
        pend = [round(d.cantidad * d.precio_unitario - d.monto_pagado) for d in deudas]
        revisar(casi(sum(pend), 21500, 1), f"deuda total = 21.500 (fue {sum(pend)})")
        revisar(any(casi(x, 20137, 1) for x in pend), f"linea canastillas ~ 20.137 ({pend})")
        revisar(any(casi(x, 1363, 1) for x in pend), f"linea sueltas ~ 1.363 ({pend})")


# ========================================================================= 3.3
def escenario_3_3():
    """El cliente abona $10.000 contra esa venta: se aplica a la primera linea
    de deuda; la segunda no se toca. No consume numero de factura hasta el
    recibo."""
    _arrancar_base()
    from controllers.cliente_controller import ClienteController
    from controllers.deuda_controller import DeudaController
    from controllers.producto_controller import ProductoController
    from controllers.recibo_controller import ReciboController
    from controllers.venta_controller import VentaController
    from database.db import SessionLocal
    from models.consecutivo import Consecutivo, NOMBRE_FACTURA
    from models.deuda import Deuda, EstadoDeuda

    pc, vc, cc = ProductoController(), VentaController(), ClienteController()
    dc, rc = DeudaController(), ReciboController()
    pc.crear("G400", "Gaseosa 400ml", 1300, 100, "unidad", 10, None, None,
             [{"nombre": "Canastilla", "factor": 24, "precio": 28800, "es_predeterminada": True}])
    prod = pc.listar_dict()[0]
    pres = prod["presentaciones"][0]
    cli = cc.crear({"nombre": "Cliente Prueba", "telefono": "3000000000"})
    venta = vc.crear_venta_directa(cli["id"], 40000, 0, [
        {"producto_id": prod["id"], "cantidad": 2, "precio_unitario": pres["precio"],
         "factor_presentacion": pres["factor"], "presentacion_id": pres["id"],
         "presentacion_nombre": pres["nombre"]},
        {"producto_id": prod["id"], "cantidad": 3, "precio_unitario": 1300, "factor_presentacion": 1},
    ])
    revisar(venta.get("ok"), f"la venta a credito se registra ({venta.get('error', '')})")
    if not venta.get("ok"):
        return

    def consecutivo() -> int:
        with SessionLocal() as s:
            c = s.get(Consecutivo, NOMBRE_FACTURA)
            return c.valor if c else 0

    antes = consecutivo()
    grupo = dc.listar_deudas_por_cliente(cli["id"])[0]
    ab = dc.registrar_abono(cli["id"], grupo["id"], 10000, "abono de prueba")
    revisar(ab.get("ok"), f"el abono de $10.000 se registra ({ab.get('error', '')})")
    revisar(consecutivo() == antes, "el abono NO consume numero de factura")

    with SessionLocal() as s:
        deudas = s.query(Deuda).filter(Deuda.venta_id == venta["venta_id"]).order_by(Deuda.id).all()
        revisar(casi(deudas[0].monto_pagado, 10000), "la 1.a linea recibe los $10.000")
        revisar(deudas[0].estado == EstadoDeuda.PENDIENTE, "la 1.a linea sigue PENDIENTE")
        revisar(casi(deudas[1].monto_pagado, 0), "la 2.a linea no se toca")

    rec = rc.datos_abono_cliente(ab["abono_id"])
    revisar(rec.get("ok") and rec.get("consecutivo"),
            f"al pedir el recibo se asigna numero ({rec.get('consecutivo')})")
    revisar(consecutivo() == antes + 1, "el recibo del abono SI consume el siguiente numero")


# ========================================================================= 3.4
def escenario_3_4():
    """Cliente con una deuda PENDIENTE de hace 18 dias (plazo = 15): esta
    bloqueado, no se le puede fiar hasta que abone."""
    _arrancar_base()
    from config import DIAS_PLAZO_FIADO
    from controllers.cliente_controller import ClienteController
    from controllers.deuda_controller import DeudaController
    from controllers.producto_controller import ProductoController
    from controllers.venta_controller import VentaController
    from database.db import SessionLocal
    from models.deuda import Deuda

    revisar(DIAS_PLAZO_FIADO == 15, f"el plazo del negocio es 15 dias (es {DIAS_PLAZO_FIADO})")
    pc, vc, cc, dc = ProductoController(), VentaController(), ClienteController(), DeudaController()
    pc.crear("ARZ", "Arroz", 3800, 200, "libra", 10, None, None, [])
    prod = pc.listar_dict()[0]
    cli = cc.crear({"nombre": "Moroso", "telefono": "3000000000"})

    # una venta a credito, fechada hace 18 dias, sin pagar -> deja la deuda vencida
    vieja = vc.crear_venta_directa(cli["id"], 0, 0, [
        {"producto_id": prod["id"], "cantidad": 1, "precio_unitario": 5000, "factor_presentacion": 1}],
        fecha_iso=(date.today() - timedelta(days=18)).isoformat())
    revisar(vieja.get("ok"), f"la venta vieja a credito se registra ({vieja.get('error', '')})")
    with SessionLocal() as s:
        d = s.query(Deuda).filter(Deuda.cliente_id == cli["id"]).first()
        if d:
            d.fecha = date.today() - timedelta(days=18)
            s.commit()

    bloqueada = vc.crear_venta_directa(cli["id"], 0, 0, [
        {"producto_id": prod["id"], "cantidad": 1, "precio_unitario": 3800, "factor_presentacion": 1}])
    revisar(not bloqueada.get("ok"), "la nueva venta a credito se rechaza")
    err = (bloqueada.get("error") or "").lower()
    revisar("mora" in err or "bloque" in err, f"el error habla de mora/bloqueo ({bloqueada.get('error')!r})")

    grupo = dc.listar_deudas_por_cliente(cli["id"])[0]
    dc.registrar_abono(cli["id"], grupo["id"], grupo["monto"], "salda la mora")
    ok2 = vc.crear_venta_directa(cli["id"], 0, 0, [
        {"producto_id": prod["id"], "cantidad": 1, "precio_unitario": 3800, "factor_presentacion": 1}])
    revisar(ok2.get("ok"), f"tras abonar, la siguiente venta a credito pasa ({ok2.get('error', '')})")


# ========================================================================= 3.5
def escenario_3_5():
    """Se hace una venta, se borra (a mano en la base), se hace otra: la nueva
    toma el numero siguiente. El contador de consecutivos nunca retrocede."""
    _arrancar_base()
    from controllers.producto_controller import ProductoController
    from controllers.venta_controller import VentaController
    from database.db import SessionLocal
    from models.recibo import Recibo
    from models.venta import Venta, VentaDetalle

    pc, vc = ProductoController(), VentaController()
    pc.crear("ARZ", "Arroz", 3800, 500, "libra", 10, None, None, [])
    prod = pc.listar_dict()[0]

    def vender():
        return vc.crear_venta_directa(0, 3800, 0, [
            {"producto_id": prod["id"], "cantidad": 1, "precio_unitario": 3800, "factor_presentacion": 1}])

    n1 = vender()["consecutivo"]
    r2 = vender()
    n2 = r2["consecutivo"]
    revisar(n2 == n1 + 1, f"las dos primeras ventas son consecutivas ({n1} y {n2})")

    # borrar la venta n2 (a mano en la base, como haría un arreglo externo): el
    # recibo queda "sin detalle" (su venta ya no existe) pero el numero no vuelve.
    with SessionLocal() as s:
        for rec in s.query(Recibo).filter(Recibo.venta_id == r2["venta_id"]).all():
            rec.venta_id = None
        s.query(VentaDetalle).filter(VentaDetalle.venta_id == r2["venta_id"]).delete()
        s.delete(s.get(Venta, r2["venta_id"]))
        s.commit()
    with SessionLocal() as s:
        revisar(s.get(Venta, r2["venta_id"]) is None, f"la venta {n2} ya no esta en la base")

    n3 = vender()["consecutivo"]
    revisar(n3 == n2 + 1, f"la nueva venta es {n2 + 1}, no reutiliza {n2} (fue {n3})")


# ========================================================================= 3.6
def escenario_3_6():
    """Facturado (mercancia despachada) y recaudado (plata que entro) son
    numeros distintos a proposito."""
    _arrancar_base()
    from controllers.cliente_controller import ClienteController
    from controllers.dashboard_controller import DashboardController
    from controllers.deuda_controller import DeudaController
    from controllers.producto_controller import ProductoController
    from controllers.venta_controller import VentaController

    pc, vc, cc, dc = ProductoController(), VentaController(), ClienteController(), DeudaController()
    pc.crear("P", "Producto", 1000, 100000, "unidad", 10, None, None, [])
    prod = pc.listar_dict()[0]
    cli = cc.crear({"nombre": "Cliente", "telefono": "3000000000"})

    hoy = date.today()
    mes_pasado = (hoy.replace(day=1) - timedelta(days=1)).replace(day=10)

    vc.crear_venta_directa(0, 100000, 0, [
        {"producto_id": prod["id"], "cantidad": 100, "precio_unitario": 1000, "factor_presentacion": 1}])
    vc.crear_venta_directa(cli["id"], 0, 0, [
        {"producto_id": prod["id"], "cantidad": 80, "precio_unitario": 1000, "factor_presentacion": 1}])
    vp = vc.crear_venta_directa(cli["id"], 0, 0, [
        {"producto_id": prod["id"], "cantidad": 50, "precio_unitario": 1000, "factor_presentacion": 1}],
        fecha_iso=mes_pasado.isoformat())
    revisar(vp.get("ok"), f"la venta del mes pasado se registra con su fecha ({vp.get('error', '')})")

    grupos = [g for g in dc.listar_deudas_por_cliente(cli["id"])
              if str(vp.get("venta_id")) in str(g["id"])]
    if grupos:
        dc.registrar_abono(cli["id"], grupos[0]["id"], 30000, "abono este mes")

    r = DashboardController().resumen()
    revisar(casi(r["ventas_mes"]["monto"], 180000, 1),
            f"facturado del mes = 180.000 (fue {r['ventas_mes']['monto']:.0f})")
    revisar(casi(r["dinero_recaudado_mes"], 130000, 1),
            f"recaudado del mes = 130.000 (fue {r['dinero_recaudado_mes']:.0f})")


# ========================================================================= 3.7
def escenario_3_7():
    """Un abono general que cubre varias facturas: el recibo tiene que decir lo
    que queda de TODA la cuenta, no solo de la primera factura."""
    _arrancar_base()
    from controllers.cliente_controller import ClienteController
    from controllers.deuda_controller import DeudaController
    from controllers.producto_controller import ProductoController
    from controllers.recibo_controller import ReciboController
    from controllers.venta_controller import VentaController
    from database.db import SessionLocal
    from models.abono_cliente import AbonoCliente

    pc, vc, cc, dc, rc = (ProductoController(), VentaController(), ClienteController(),
                          DeudaController(), ReciboController())
    pc.crear("ARZ", "Arroz", 3333, 1000, "libra", 10, None, None, [])
    prod = pc.listar_dict()[0]
    cli = cc.crear({"nombre": "Cliente", "telefono": "3000000000"})["id"]

    def fiar(cantidad):
        return vc.crear_venta_directa(cli, 0, 0, [
            {"producto_id": prod["id"], "cantidad": cantidad, "precio_unitario": 3333,
             "factor_presentacion": 1}])

    fiar(3)   # 9.999
    fiar(2)   # 6.666  -> debe 16.665 en total

    # Abono que paga la 1.a factura entera y parte de la 2.a, dejando 1.000.
    ab = dc.registrar_abono_general(cli, 15665)
    revisar(ab.get("ok"), f"el abono general se registra ({ab.get('error', '')})")
    with SessionLocal() as s:
        revisar(s.get(AbonoCliente, ab["abono_id"]).venta_id is None,
                "un abono repartido en 2 facturas no se atribuye a una sola")
    rec = rc.datos_abono_cliente(ab["abono_id"])
    revisar(casi(rec["deuda_pendiente"], 1000),
            f"el recibo dice que quedan 1.000 (dice {rec['deuda_pendiente']})")
    revisar(casi(rec["total_abonado"], 15665), "el recibo dice que se abonaron 15.665")

    # Un abono que toca una sola factura sigue atribuido a ella.
    ab2 = dc.registrar_abono_general(cli, 400)
    with SessionLocal() as s:
        revisar(s.get(AbonoCliente, ab2["abono_id"]).venta_id is not None,
                "un abono que toca una sola factura queda ligado a ella")
    rec2 = rc.datos_abono_cliente(ab2["abono_id"])
    revisar(casi(rec2["deuda_pendiente"], 600),
            f"y su recibo dice que quedan 600 (dice {rec2['deuda_pendiente']})")


# ========================================================================= 3.8
def escenario_3_8():
    """Editar un apunte de caja que ya no existe da error y NO crea nada."""
    _arrancar_base()
    from controllers.caja_controller import CajaController

    cj = CajaController()
    r = cj.editar(99999, "entra", 1000, "no existe")
    revisar(not r.get("ok"), "editar un apunte inexistente falla")
    revisar(len(cj.listar()) == 0, f"sin apuntes huerfanos (hay {len(cj.listar())})")

    ok = cj.registrar("entra", 5000, "venta suelta")
    revisar(ok.get("ok"), "registrar un apunte funciona")
    ed = cj.editar(ok["id"], "sale", 2000, "compra", "insumos")
    filas = cj.listar()
    revisar(ed.get("ok") and len(filas) == 1, f"editar no duplica filas (hay {len(filas)})")
    revisar(filas[0]["tipo"] == "sale" and casi(filas[0]["monto"], 2000)
            and filas[0]["concepto"] == "compra" and filas[0]["categoria"] == "insumos",
            "los datos quedan cambiados")
    revisar(cj.editar(ok["id"], "sale", 0, "x").get("ok") is False
            and casi(cj.listar()[0]["monto"], 2000),
            "una edicion invalida no cambia el apunte")


# ========================================================================= 3.9
def escenario_3_9():
    """El cuadre de inventario no se asusta por el ruido de los decimales."""
    _arrancar_base()
    from controllers.inventario_controller import InventarioController
    from controllers.producto_controller import ProductoController
    from controllers.venta_controller import VentaController

    pc, vc, ic = ProductoController(), VentaController(), InventarioController()
    pc.crear("QSO", "Queso", 1000, 0, "kilogramo", 1, None, None, [])
    pid = pc.listar_dict()[0]["id"]
    for q in (0.1, 0.2, 0.3):
        ic.registrar_produccion(pid, q, "entrada de prueba")
    v = vc.crear_venta_directa(0, 600, 0, [
        {"producto_id": pid, "cantidad": 0.6, "precio_unitario": 1000, "factor_presentacion": 1}])
    revisar(v.get("ok"), f"se vende todo el queso ({v.get('error', '')})")
    revisar(ic.verificar_cuadre() == [], f"cuadre limpio con fracciones ({ic.verificar_cuadre()})")

    # Pero un descuadre de verdad sigue apareciendo.
    from database.db import SessionLocal
    from models.producto import Producto
    with SessionLocal() as s:
        s.get(Producto, pid).stock = 5   # tocado por fuera del libro
        s.commit()
    revisar(len(ic.verificar_cuadre()) == 1, "un stock tocado a mano si se detecta")


# ========================================================================= 3.10
def escenario_3_10():
    """Limpiar manteniendo productos: se conserva el stock y el cuadre queda
    limpio de inmediato, sin esperar a reiniciar la aplicacion."""
    _arrancar_base()

    from controllers.backup_controller import BackupController
    from controllers.cliente_controller import ClienteController
    from controllers.inventario_controller import InventarioController
    from controllers.producto_controller import ProductoController
    from controllers.venta_controller import VentaController
    from database.db import SessionLocal
    from models.cliente import Cliente
    from models.producto import Producto
    from models.venta import Venta

    pc, vc, cc = ProductoController(), VentaController(), ClienteController()
    pc.crear("ARZ", "Arroz", 3800, 100, "libra", 10, None, None, [])
    pc.crear("VAC", "Producto sin stock", 1000, 0, "unidad", 10, None, None, [])
    prod = next(p for p in pc.listar_dict() if p["codigo"] == "ARZ")
    cli = cc.crear({"nombre": "Cliente", "telefono": "3000000000"})["id"]
    vc.crear_venta_directa(cli, 3800, 0, [
        {"producto_id": prod["id"], "cantidad": 1, "precio_unitario": 3800,
         "factor_presentacion": 1}])

    destino = str(Path(os.environ["DM_DATA_DIR"]) / "export.db")   # dentro de la carpeta temporal del escenario
    res = BackupController().limpiar_manteniendo_productos(destino)
    revisar(res.get("ok"), f"la limpieza termina ({res.get('error', '')})")

    with SessionLocal() as s:
        revisar(s.query(Venta).count() == 0 and s.query(Cliente).count() == 0,
                "ventas y clientes quedan vacios")
        revisar(casi(s.get(Producto, prod["id"]).stock, 99, 0.001),
                "el stock se conserva (99)")
    descuadrados = InventarioController().verificar_cuadre()
    revisar(descuadrados == [],
            f"cuadre limpio sin reiniciar ({[d['producto'] for d in descuadrados]})")


ESCENARIOS = {
    "3.1": ("3.1  Presentaciones", escenario_3_1),
    "3.2": ("3.2  Fiado proporcional", escenario_3_2),
    "3.3": ("3.3  Abono repartido en orden", escenario_3_3),
    "3.4": ("3.4  Bloqueo por mora", escenario_3_4),
    "3.5": ("3.5  Numeracion que no se reutiliza", escenario_3_5),
    "3.6": ("3.6  Recaudado vs facturado", escenario_3_6),
    "3.7": ("3.7  Recibo de abono sobre varias facturas", escenario_3_7),
    "3.8": ("3.8  Editar apuntes de caja", escenario_3_8),
    "3.9": ("3.9  Cuadre con decimales", escenario_3_9),
    "3.10": ("3.10 Limpiar manteniendo productos", escenario_3_10),
}


def _correr_uno(clave: str) -> int:
    titulo, fn = ESCENARIOS[clave]
    print(f"\n{titulo}")
    try:
        fn()
    except Exception:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        _FALLOS.append(f"{titulo}: EXCEPCION")
    return 1 if _FALLOS else 0


def main() -> int:
    print("CONTRATO - los ejemplos numericos del  3 del plan\n" + "=" * 55)
    fallidos = []
    for clave, (titulo, _fn) in ESCENARIOS.items():
        carpeta = tempfile.mkdtemp(prefix=f"dm_contrato_{clave}_")
        entorno = {**os.environ, "DM_DATA_DIR": carpeta, "PYTHONIOENCODING": "utf-8"}
        res = subprocess.run(
            [sys.executable, str(Path(__file__)), clave],
            env=entorno, capture_output=True, text=True, encoding="utf-8",
        )
        print(res.stdout.rstrip())
        if res.stderr.strip():
            print(res.stderr.rstrip())
        if res.returncode != 0:
            fallidos.append(titulo)
        shutil.rmtree(carpeta, ignore_errors=True)      # cada escenario limpia su carpeta temporal

    print("\n" + "=" * 55)
    if fallidos:
        print(f"{len(fallidos)} ESCENARIO(S) CON FALLOS:")
        for f in fallidos:
            print(f"  - {f}")
        return 1
    print("TODO EL CONTRATO SE CUMPLE")
    return 0


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] in ESCENARIOS:
        raise SystemExit(_correr_uno(sys.argv[1]))
    raise SystemExit(main())
