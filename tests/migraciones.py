"""Migraciones: una base de una version anterior se actualiza sin perder datos.

    venv\\Scripts\\python tests\\migraciones.py

`fixtures/esquema_stith.sql` es el esquema (solo DDL) que dejaba la ultima version
con el subsistema de vendedores. Aqui se le cargan datos de ejemplo, se corre
`init_db()` del codigo actual y se comprueba que:
  - no se pierde ni se altera ningun dato que la aplicacion actual sigue usando,
  - el esquema queda igual al de una base nueva,
  - la base queda sana (integrity_check, foreign_key_check) y usable,
  - repetir la migracion no cambia nada,
  - una migracion interrumpida antes no impide arrancar.
Todo sobre bases temporales; nunca se toca la base real.
"""
from __future__ import annotations

import os
import sqlite3
from pathlib import Path

import _arnes as arnes
from _arnes import casi, revisar

FIXTURES = Path(__file__).resolve().parent / "fixtures"

DATOS_STITH = """
INSERT INTO zonas VALUES (1, 'Centro');
INSERT INTO ubicaciones VALUES (1, 1, 'Santander', 'Velez', NULL, NULL, 'Centro');
INSERT INTO empleados VALUES (1, 'Vendedor Viejo', '111', '300', 'v@x.co', NULL, 1,
    'Santander', 'Velez', NULL, NULL, NULL, 'Calle 1', NULL, 1);
INSERT INTO usuarios VALUES (1, '111', 'hash-de-prueba', 'ADMIN', 1);
INSERT INTO categorias VALUES (1, 'Bebidas');
INSERT INTO productos VALUES (1, '1001', NULL, 'Gaseosa', 1, 1300, 100, 10, 'unidad');
INSERT INTO productos VALUES (2, '1002', '7701234567890', 'Arroz', NULL, 3800, 52, 15, 'libra');
INSERT INTO presentaciones_producto VALUES (1, 1, 'Canastilla', 24, 28800, 1);
INSERT INTO clientes VALUES (1, 'NATURAL', 'Ana', 'CC', '123', '300', NULL, 0, NULL, NULL,
    'Santander', 'Velez', NULL, NULL, 'Centro', 'Cra 1', NULL, 1);
INSERT INTO clientes VALUES (2, 'NATURAL', 'Beto', 'CC', '456', '301', NULL, 0, NULL, NULL,
    'Santander', 'Velez', NULL, NULL, NULL, NULL, NULL, NULL);
INSERT INTO asignaciones VALUES (1, 1, 1, '2026-08-01', '2026-08-01 08:00:00', '2026-08-30', 'ABIERTA');
INSERT INTO ventas VALUES (1, 1, NULL, NULL, 1, '2026-09-01 10:00:00', 'CREDITO', 4000, 0);
INSERT INTO ventas VALUES (2, 2, 1, 1, 2, '2026-09-02 11:00:00', 'CONTADO', 3800, 0);
INSERT INTO venta_detalle VALUES (1, 1, 1, 2, 1300, NULL, 1, NULL);
INSERT INTO venta_detalle VALUES (2, 1, 2, 2, 3800, NULL, 1, NULL);
INSERT INTO venta_detalle VALUES (3, 2, 2, 1, 3800, NULL, 1, NULL);
INSERT INTO deudas VALUES (1, 1, NULL, 1, NULL, 1, 2, 1000, 0, '2026-09-01', 'PENDIENTE', NULL);
INSERT INTO deudas VALUES (2, 1, NULL, 2, NULL, 1, 2, 2100, 500, '2026-09-01', 'PENDIENTE', NULL);
INSERT INTO abonos_cliente VALUES (1, 1, NULL, 1, 3, '2026-09-05 09:00:00', 500, 'abono de prueba');
INSERT INTO recibos VALUES (1, 'VENTA', '2026-09-01 10:00:00', 'Venta a Ana', 1, NULL, NULL, NULL, NULL);
INSERT INTO recibos VALUES (2, 'VENTA', '2026-09-02 11:00:00', 'Venta a Beto', 2, NULL, NULL, NULL, NULL);
INSERT INTO recibos VALUES (3, 'ABONO_CLIENTE', '2026-09-05 09:00:00', 'Abono de Ana', NULL, NULL, NULL, 1, NULL);
INSERT INTO consecutivos VALUES ('factura', 3);
INSERT INTO movimientos_inventario VALUES (1, 1, 'PRODUCCION', 102, 102, '2026-08-30 08:00:00', 'inicial', NULL);
INSERT INTO movimientos_inventario VALUES (2, 1, 'SALIDA_VENTA', -2, 100, '2026-09-01 10:00:00', 'venta', NULL);
INSERT INTO movimientos_inventario VALUES (3, 2, 'PRODUCCION', 55, 55, '2026-08-30 08:00:00', 'inicial', NULL);
INSERT INTO movimientos_inventario VALUES (4, 2, 'SALIDA_VENTA', -2, 53, '2026-09-01 10:00:00', 'venta', NULL);
INSERT INTO movimientos_inventario VALUES (5, 2, 'SALIDA_VENTA', -1, 52, '2026-09-02 11:00:00', 'venta', NULL);
INSERT INTO historial_acciones VALUES (1, '2026-09-01 10:00:00', 'VENTA', 'Venta a Ana', 'Ana');
"""


def _base_legacy(con_datos: bool = True) -> Path:
    """Crea dm.db con el esquema viejo (y datos) en la carpeta temporal."""
    ruta = Path(os.environ["DM_DATA_DIR"]) / "dm.db"
    con = sqlite3.connect(ruta)
    con.executescript((FIXTURES / "esquema_stith.sql").read_text(encoding="utf-8"))
    if con_datos:
        con.executescript(DATOS_STITH)
    con.commit()
    con.close()
    return ruta


def _consultar(ruta, sql, *params):
    con = sqlite3.connect(ruta)
    try:
        return con.execute(sql, params).fetchall()
    finally:
        con.close()


def _esquema(ruta) -> dict[str, list[tuple]]:
    """tabla -> [(columna, notnull)] ordenado, para comparar estructuras."""
    con = sqlite3.connect(ruta)
    try:
        tablas = [f[0] for f in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY 1")]
        return {t: sorted((c[1], c[3]) for c in con.execute(f'PRAGMA table_info("{t}")')) for t in tablas}
    finally:
        con.close()


def _volcado(ruta) -> list:
    """Todo el contenido de la base, para comparar antes/despues de una migracion."""
    con = sqlite3.connect(ruta)
    try:
        salida = []
        for (t,) in con.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY 1").fetchall():
            salida.append((t, con.execute(f'SELECT * FROM "{t}" ORDER BY 1').fetchall()))
        return salida
    finally:
        con.close()


# ============================================================ M1
def escenario_m1():
    """Base 'Stith' con datos: migra sin perder nada y queda sana."""
    ruta = _base_legacy()
    from database.db import init_db

    init_db()

    tablas = {f[0] for f in _consultar(ruta, "SELECT name FROM sqlite_master WHERE type='table'")}
    for muerta in ("usuarios", "empleados", "asignaciones", "asignacion_detalle", "cierres",
                   "entregas_dinero", "entregas_mercancia", "zonas", "ubicaciones"):
        revisar(muerta not in tablas, f"la tabla del subsistema viejo '{muerta}' ya no existe")

    cuenta = lambda t: _consultar(ruta, f"SELECT COUNT(*) FROM {t}")[0][0]  # noqa: E731
    for tabla, esperado in (("clientes", 2), ("productos", 2), ("ventas", 2), ("venta_detalle", 3),
                            ("deudas", 2), ("abonos_cliente", 1), ("recibos", 3),
                            ("movimientos_inventario", 5), ("presentaciones_producto", 1),
                            ("categorias", 1), ("historial_acciones", 1)):
        revisar(cuenta(tabla) == esperado, f"{tabla}: {esperado} filas conservadas (hay {cuenta(tabla)})")

    # Valores concretos, no solo cantidades.
    ana = _consultar(ruta, "SELECT nombre, identificacion, telefono, zona, es_tienda FROM clientes WHERE id=1")[0]
    revisar(ana == ("Ana", "123", "300", "Centro", 0), f"cliente 1 conserva sus datos y su zona pasa a texto ({ana})")
    beto = _consultar(ruta, "SELECT zona FROM clientes WHERE id=2")[0]
    revisar(beto == (None,), "el cliente sin zona sigue sin zona")
    v = _consultar(ruta, "SELECT consecutivo, cliente_id, tipo_pago, monto_efectivo, monto_electronico, fecha "
                         "FROM ventas ORDER BY id")
    revisar(v == [(1, 1, "CREDITO", 4000.0, 0.0, "2026-09-01 10:00:00.000000"),
                  (2, 2, "CONTADO", 3800.0, 0.0, "2026-09-02 11:00:00.000000")] or
            [x[:5] for x in v] == [(1, 1, "CREDITO", 4000.0, 0.0), (2, 2, "CONTADO", 3800.0, 0.0)],
            f"ventas conservan consecutivo, cliente, tipo y montos ({v})")
    d = _consultar(ruta, "SELECT id, venta_id, cantidad, precio_unitario, monto_pagado, estado FROM deudas ORDER BY id")
    revisar(d == [(1, 1, 2.0, 1000.0, 0.0, "PENDIENTE"), (2, 1, 2.0, 2100.0, 500.0, "PENDIENTE")],
            f"deudas conservan monto, pagado y estado ({d})")
    pend = sum(c * p - pag for _, _, c, p, pag, _ in d)
    revisar(casi(pend, 5700, 0.001), f"saldo pendiente total sigue siendo 5.700 ({pend})")
    ab = _consultar(ruta, "SELECT cliente_id, venta_id, consecutivo, monto FROM abonos_cliente")
    revisar(ab == [(1, 1, 3, 500.0)], f"el abono conserva su venta, su numero de recibo y su monto ({ab})")
    revisar(_consultar(ruta, "SELECT stock FROM productos ORDER BY id") == [(100.0,), (52.0,)],
            "el stock de cada producto se conserva")
    revisar(_consultar(ruta, "SELECT codigo_barras FROM productos WHERE id=2") == [("7701234567890",)],
            "el codigo de barras se conserva")
    revisar(_consultar(ruta, "SELECT valor FROM consecutivos WHERE nombre='factura'") == [(3,)],
            "el contador de facturas se conserva")

    # Salud de la base.
    revisar(_consultar(ruta, "PRAGMA integrity_check") == [("ok",)], "integrity_check = ok")
    huerfanas = _consultar(ruta, "PRAGMA foreign_key_check")
    revisar(huerfanas == [], f"foreign_key_check sin referencias rotas ({huerfanas[:3]})")

    # Esquema igual al de una base nueva.
    from models.base import Base
    from sqlalchemy import create_engine
    nueva = Path(os.environ["DM_DATA_DIR"]) / "nueva.db"
    Base.metadata.create_all(create_engine(f"sqlite:///{nueva}"))
    esq_migrada, esq_nueva = _esquema(ruta), _esquema(nueva)
    for t, cols in esq_nueva.items():
        nombres_nuevos = [c[0] for c in cols]
        nombres_migrados = [c[0] for c in esq_migrada.get(t, [])]
        revisar(nombres_nuevos == nombres_migrados,
                f"tabla {t}: mismas columnas que una base nueva"
                + ("" if nombres_nuevos == nombres_migrados
                   else f" (faltan {set(nombres_nuevos) - set(nombres_migrados)}, sobran {set(nombres_migrados) - set(nombres_nuevos)})"))
    sobrantes = set(esq_migrada) - set(esq_nueva)
    revisar(not sobrantes, f"no quedan tablas de mas ({sobrantes})")


# ============================================================ M2
def escenario_m2():
    """La base migrada se usa de verdad, y migrar otra vez no cambia nada."""
    ruta = _base_legacy()
    from database.db import init_db

    init_db()
    despues_de_una = _volcado(ruta)
    init_db()
    init_db()
    revisar(_volcado(ruta) == despues_de_una, "repetir init_db() deja la base exactamente igual")

    from controllers.dashboard_controller import DashboardController
    from controllers.deuda_controller import DeudaController
    from controllers.inventario_controller import InventarioController
    from controllers.producto_controller import ProductoController
    from controllers.recibo_controller import ReciboController
    from controllers.venta_controller import VentaController

    revisar(InventarioController().verificar_cuadre() == [], "el inventario migrado cuadra con sus movimientos")
    deudores = DeudaController().listar_deudores()
    revisar(len(deudores) == 1 and casi(deudores[0]["monto"], 5700, 0.01),
            f"la cartera migrada muestra 1 deudor con 5.700 ({deudores})")
    resumen = DashboardController().resumen()
    revisar(casi(resumen["deudas_pendientes"]["monto"], 5700, 0.01), "el dashboard ve la misma deuda")
    revisar(len(ReciboController().listar()) == 3, "los 3 recibos aparecen en el listado")
    revisar(ReciboController().datos_impresion(1).get("ok"), "la factura 1 migrada se puede preparar para imprimir")
    revisar(ReciboController().datos_impresion(3).get("ok"), "el recibo de abono 3 migrado se puede preparar")
    revisar(len(ProductoController().listar_dict()) == 2, "el catalogo se lista")

    prod = next(p for p in ProductoController().listar_dict() if p["codigo"] == "1002")
    venta = VentaController().crear_venta_directa(0, 3800, 0, [
        {"producto_id": prod["id"], "cantidad": 1, "precio_unitario": 3800, "factor_presentacion": 1}])
    revisar(venta.get("ok") and venta["consecutivo"] == 4,
            f"la primera venta nueva sigue la numeracion (4) ({venta})")
    ab = DeudaController().registrar_abono_general(1, 700)
    revisar(ab.get("ok"), f"se puede abonar a una deuda migrada ({ab.get('error', '')})")
    revisar(InventarioController().verificar_cuadre() == [], "y el cuadre sigue limpio tras operar")


# ============================================================ M3
def escenario_m3():
    """Una migracion que se interrumpio antes (quedo una tabla '*_nueva') no impide arrancar."""
    ruta = _base_legacy()
    con = sqlite3.connect(ruta)
    # Lo que queda si el programa se cerro justo entre CREATE TABLE y el commit.
    for t in ("clientes_nueva", "ventas_nueva", "deudas_nueva", "recibos_nueva",
              "abonos_cliente_nueva", "movimientos_inventario_nueva"):
        con.execute(f"CREATE TABLE {t} (id INTEGER)")
    con.commit()
    con.close()

    from database.db import init_db

    try:
        init_db()
        revisar(True, "init_db() arranca aunque haya tablas '*_nueva' de una migracion interrumpida")
    except Exception as e:  # noqa: BLE001
        revisar(False, f"init_db() arranca aunque haya tablas '*_nueva' sobrantes [{type(e).__name__}: {str(e)[:70]}]")
        return
    tablas = {f[0] for f in _consultar(ruta, "SELECT name FROM sqlite_master WHERE type='table'")}
    revisar(not any(t.endswith("_nueva") for t in tablas), "no queda ninguna tabla '*_nueva'")
    revisar(_consultar(ruta, "SELECT COUNT(*) FROM clientes")[0][0] == 2, "y los clientes siguen ahi")


# ============================================================ M4
def escenario_m4():
    """Una base vacia (primer inicio) y una base que ya esta al dia no se alteran."""
    from database.db import init_db

    ruta = Path(os.environ["DM_DATA_DIR"]) / "dm.db"
    init_db()
    revisar(ruta.exists(), "el primer inicio crea la base")
    fresca = _volcado(ruta)
    init_db()
    revisar(_volcado(ruta) == fresca, "un segundo arranque no cambia nada")
    revisar(_consultar(ruta, "PRAGMA integrity_check") == [("ok",)], "la base nueva esta sana")
    revisar(_consultar(ruta, "PRAGMA foreign_key_check") == [], "la base nueva no tiene referencias rotas")


# ============================================================ M5
def escenario_m5():
    """El chequeo de integridad avisa de una referencia rota y no da falsas alarmas."""
    from database.db import init_db, verificar_integridad

    init_db()
    sano = verificar_integridad()
    revisar(sano == {"integridad": [], "referencias_rotas": []}, f"una base sana no da alarmas ({sano})")

    ruta = Path(os.environ["DM_DATA_DIR"]) / "dm.db"
    con = sqlite3.connect(ruta)       # sin foreign_keys: permite dejar una fila huerfana
    con.execute("INSERT INTO ventas (id, consecutivo, cliente_id, fecha, tipo_pago, monto_efectivo, "
                "monto_electronico) VALUES (1, 1, 999, '2026-09-01 10:00:00', 'CONTADO', 0, 0)")
    con.commit()
    con.close()
    roto = verificar_integridad()
    revisar(len(roto["referencias_rotas"]) == 1 and roto["referencias_rotas"][0][0] == "ventas",
            f"una venta de un cliente inexistente se detecta ({roto['referencias_rotas']})")


# ============================================================ M6
def escenario_m6():
    """Al abrir, la copia del dia se toma ANTES de migrar: guarda el estado de antes."""
    ruta = _base_legacy()
    from config import BACKUPS_DIR
    from controllers.arranque import preparar_datos

    r = preparar_datos()
    revisar(r["copia"] and r["copia"].get("ok"), f"se crea la copia automatica del dia ({r['copia']})")
    copias = sorted(Path(BACKUPS_DIR).glob("dm_auto_*.db"))
    revisar(len(copias) == 1, f"hay una copia automatica ({len(copias)})")

    antes = sqlite3.connect(copias[0])
    tablas_copia = {f[0] for f in antes.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    cols_clientes = {f[1] for f in antes.execute("PRAGMA table_info(clientes)")}
    n_clientes = antes.execute("SELECT COUNT(*) FROM clientes").fetchone()[0]
    antes.close()
    revisar("usuarios" in tablas_copia and "zona_id" in cols_clientes,
            "la copia conserva el esquema ANTERIOR (todavia con 'usuarios' y 'zona_id')")
    revisar(n_clientes == 2, "y todos los datos de antes de actualizar")

    tablas_vivas = {f[0] for f in _consultar(ruta, "SELECT name FROM sqlite_master WHERE type='table'")}
    revisar("usuarios" not in tablas_vivas, "mientras que la base en uso ya esta migrada")


# ============================================================ M7
def escenario_m7():
    """Si la copia falla, la aplicacion abre igual (y la base se migra)."""
    ruta = _base_legacy()
    import controllers.backup_controller as bcm
    from controllers.arranque import preparar_datos

    def _copia_rota(self):
        raise OSError("disco de copias no disponible (inyectado)")

    bcm.BackupController.crear_automatica_del_dia = _copia_rota
    r = preparar_datos()
    revisar(r["copia"] is None, "se registra que no hubo copia")
    tablas = {f[0] for f in _consultar(ruta, "SELECT name FROM sqlite_master WHERE type='table'")}
    revisar("usuarios" not in tablas and "apuntes_caja" in tablas, "pero la base se migra y la aplicacion puede abrir")


# ============================================================ M8
def escenario_m8():
    """Una base nueva trae las tablas y columnas de las devoluciones."""
    from database.db import init_db

    init_db()
    ruta = Path(os.environ["DM_DATA_DIR"]) / "dm.db"
    tablas = {f[0] for f in _consultar(ruta, "SELECT name FROM sqlite_master WHERE type='table'")}
    revisar({"devoluciones", "devolucion_detalle"} <= tablas, "tablas devoluciones y devolucion_detalle")
    revisar("monto_devuelto" in {f[1] for f in _consultar(ruta, "PRAGMA table_info(deudas)")}, "columna deudas.monto_devuelto")
    revisar("devolucion_id" in {f[1] for f in _consultar(ruta, "PRAGMA table_info(recibos)")}, "columna recibos.devolucion_id")


# ============================================================ M9
def escenario_m9():
    """Una base vieja con datos recibe las columnas nuevas sin cambiar lo que habia."""
    ruta = _base_legacy()
    from database.db import SessionLocal, init_db, verificar_integridad
    from models.deuda import Deuda

    init_db()
    revisar("monto_devuelto" in {f[1] for f in _consultar(ruta, "PRAGMA table_info(deudas)")},
            "deudas.monto_devuelto aparece tras migrar")
    revisar("devolucion_id" in {f[1] for f in _consultar(ruta, "PRAGMA table_info(recibos)")},
            "recibos.devolucion_id aparece tras migrar")
    filas = _consultar(ruta, "SELECT id, monto_devuelto, monto_pagado FROM deudas ORDER BY id")
    revisar(filas == [(1, 0.0, 0.0), (2, 0.0, 500.0)], f"con 0 devuelto en las deudas que ya existian ({filas})")
    with SessionLocal() as s:
        pendientes = sum(d.monto_pendiente for d in s.query(Deuda).all())
    revisar(casi(pendientes, 5700, 0.001), f"y el saldo pendiente sigue siendo 5.700 ({pendientes})")
    revisar(verificar_integridad() == {"integridad": [], "referencias_rotas": []}, "la base queda sana")


ESCENARIOS = {
    "m1": ("M1  Migrar una base antigua con datos", escenario_m1),
    "m2": ("M2  La base migrada se usa y es idempotente", escenario_m2),
    "m3": ("M3  Migracion interrumpida antes", escenario_m3),
    "m4": ("M4  Primer inicio y arranque repetido", escenario_m4),
    "m5": ("M5  Chequeo de integridad", escenario_m5),
    "m6": ("M6  La copia del dia se toma antes de migrar", escenario_m6),
    "m7": ("M7  Si la copia falla, la aplicacion abre igual", escenario_m7),
    "m8": ("M8  Esquema de devoluciones en una base nueva", escenario_m8),
    "m9": ("M9  Esquema de devoluciones en una base migrada", escenario_m9),
}

if __name__ == "__main__":
    arnes.ejecutar(__file__, ESCENARIOS, "MIGRACIONES - actualizar bases de versiones anteriores")
