"""La interfaz de verdad: pantallas, botones y diálogos, en modo `offscreen`.

    venv\\Scripts\\python tests\\interfaz.py

Se crea la ventana principal completa (sin mostrar nada en la pantalla real: Qt dibuja
en memoria) y se manejan las pantallas como lo haria una persona: abrir cada apartado,
agregar un producto, cobrar, devolver. Los cuadros de aviso (QMessageBox) se
sustituyen por respuestas automaticas y se anotan.

LO QUE ESTO NO VERIFICA: el aspecto visual (colores, alineaciones, tamaños, cortes de
texto), la impresion real y la vista previa en PDF (QtWebEngine). Eso sigue
necesitando que una persona mire la aplicacion.
"""
from __future__ import annotations

import logging
import os
import sys
import time

os.environ["QT_QPA_PLATFORM"] = "offscreen"          # antes de importar Qt

import _arnes as arnes
from _arnes import arrancar_base, casi, revisar

AVISOS: list[tuple[str, str, str]] = []     # (tipo, titulo, texto) de cada QMessageBox
ERRORES: list[str] = []                     # excepciones no atrapadas y tareas de fondo que fallaron


def _preparar_qt():
    """QApplication, tema, avisos automaticos y captura de errores."""
    from PySide6.QtWidgets import QApplication, QMessageBox

    app = QApplication.instance() or QApplication(sys.argv)
    from interfaz import tema
    tema.aplicar(app)

    def hook(tipo, valor, rastro):
        ERRORES.append(f"{tipo.__name__}: {valor}")
    sys.excepthook = hook

    class _Captura(logging.Handler):
        def emit(self, registro):
            if registro.levelno >= logging.ERROR:
                ERRORES.append(f"{registro.name}: {registro.getMessage()[:160]}")
    logging.getLogger().addHandler(_Captura())

    def respuesta(tipo, devuelve):
        def _f(*args, **kwargs):
            textos = [a for a in args if isinstance(a, str)]
            AVISOS.append((tipo, textos[0] if textos else "", textos[1] if len(textos) > 1 else ""))
            return devuelve
        return staticmethod(_f)

    QMessageBox.information = respuesta("info", QMessageBox.StandardButton.Ok)
    QMessageBox.warning = respuesta("aviso", QMessageBox.StandardButton.Ok)
    QMessageBox.critical = respuesta("error", QMessageBox.StandardButton.Ok)
    QMessageBox.question = respuesta("pregunta", QMessageBox.StandardButton.Yes)
    QMessageBox.exec = lambda self: 0              # el cuadro "¿ver la factura?" de Vender
    return app


def esperar(condicion, segundos: float = 20.0) -> bool:
    from PySide6.QtWidgets import QApplication

    limite = time.time() + segundos
    while time.time() < limite:
        QApplication.processEvents()
        if condicion():
            return True
        time.sleep(0.01)
    return condicion()


def asentar() -> None:
    """Espera a que terminen las tareas de fondo y entrega sus resultados a la interfaz."""
    from PySide6.QtCore import QThreadPool
    from PySide6.QtWidgets import QApplication

    for _ in range(3):
        QThreadPool.globalInstance().waitForDone(15000)
        for _ in range(20):
            QApplication.processEvents()
            time.sleep(0.005)


def _ventana(con_semilla: bool = False):
    arrancar_base()
    if con_semilla:
        from controllers.inventario_semilla import asegurar_inventario_semilla
        asegurar_inventario_semilla()
    app = _preparar_qt()
    from interfaz.ventana_principal import VentanaPrincipal

    v = VentanaPrincipal()
    v.show()
    asentar()
    return app, v


def _ids(ventana) -> list[str]:
    return list(ventana._por_id)


# ============================================================ G1
def escenario_g1():
    """Todos los apartados se abren sin errores y sin congelar la ventana (con 2.600 productos)."""
    app, v = _ventana(con_semilla=True)
    revisar(not ERRORES, f"la ventana principal arranca sin errores ({ERRORES[:2]})")
    ids = _ids(v)
    revisar(len(ids) >= 10, f"hay {len(ids)} apartados")
    for pid in ids:
        t0 = time.time()
        v.mostrar(pid)
        bloqueo = time.time() - t0
        asentar()
        revisar(bloqueo < 1.5, f"«{pid}»: abrir el apartado no congela la ventana ({bloqueo:.2f} s en el hilo de la interfaz)")
    revisar(not ERRORES, f"ningun apartado dejo errores ni tareas de fondo falladas ({ERRORES[:3]})")
    revisar(not [a for a in AVISOS if a[0] in ("aviso", "error")], f"ni mensajes de error al usuario ({AVISOS[:2]})")
    v.close()
    asentar()


# ============================================================ G2
def escenario_g2():
    """Una venta completa desde la pantalla de Vender: se cobra una sola vez aunque se haga clic dos veces."""
    arrancar_base()
    from controllers.producto_controller import ProductoController

    ProductoController().crear("A", "Arroz", 3800, 50, "libra", 5, None, None, [])
    ProductoController().crear("G", "Gaseosa", 1300, 100, "unidad", 5, None, None, [])
    app, v = _ventana()
    v.mostrar("vender")
    pagina = v.paginas.currentWidget()
    revisar(esperar(lambda: len(pagina._catalogo) == 2), f"el catalogo carga en la pantalla ({len(pagina._catalogo)})")

    arroz = next(p for p in pagina._catalogo if p["codigo"] == "A")
    gaseosa = next(p for p in pagina._catalogo if p["codigo"] == "G")
    pagina._agregar(arroz)
    pagina._agregar(gaseosa)
    pagina._agregar(arroz)          # el mismo producto otra vez: suma, no duplica
    revisar(len(pagina._lineas) == 2, f"el carrito tiene 2 lineas ({len(pagina._lineas)})")
    arroz_linea = next(ln for ln in pagina._lineas if ln.producto["codigo"] == "A")
    revisar(arroz_linea.cant.value() == 2, "y el arroz repetido quedo en cantidad 2")
    total = 2 * 3800 + 1300
    revisar(pagina._total() == total, f"el total de la pantalla es {total} ({pagina._total()})")
    revisar(pagina._efectivo.value() == total, "el efectivo se llena solo con el total (venta normal)")
    revisar("8.900" in pagina._btn_cobrar.text(), f"el boton muestra el total ({pagina._btn_cobrar.text().strip()})")

    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    QTest.mouseClick(pagina._btn_cobrar, Qt.MouseButton.LeftButton)
    QTest.mouseClick(pagina._btn_cobrar, Qt.MouseButton.LeftButton)      # doble clic accidental
    revisar(not pagina._btn_cobrar.isEnabled(), "el boton queda bloqueado mientras guarda (el 2.o clic no hace nada)")
    asentar()

    from database.db import SessionLocal
    from models.producto import Producto
    from models.venta import Venta

    with SessionLocal() as s:
        revisar(s.query(Venta).count() == 1, f"el doble clic registro UNA sola venta ({s.query(Venta).count()})")
        stock = {p.codigo: p.stock for p in s.query(Producto)}
    revisar(stock == {"A": 48.0, "G": 99.0}, f"el stock bajo exactamente lo vendido ({stock})")
    revisar(len(pagina._lineas) == 0 and pagina._total() == 0, "el carrito queda vacio, listo para la siguiente")
    revisar(not ERRORES, f"sin errores ({ERRORES[:2]})")
    v.close()
    asentar()


# ============================================================ G5
def escenario_g5():
    """Editar desde la pantalla un producto vendido por presentacion (el defecto de las claves foraneas)."""
    arrancar_base()
    from controllers.cliente_controller import ClienteController
    from controllers.producto_controller import ProductoController
    from controllers.venta_controller import VentaController

    pc = ProductoController()
    pc.crear("G", "Gaseosa", 1300, 100, "unidad", 5, None, None,
             [{"nombre": "Canastilla", "factor": 24, "precio": 28800, "es_predeterminada": True}])
    prod = pc.listar_dict()[0]
    cli = ClienteController().crear({"nombre": "Ana", "telefono": "300"})["id"]
    pres = prod["presentaciones"][0]
    VentaController().crear_venta_directa(cli, 28800, 0, [{
        "producto_id": prod["id"], "cantidad": 1, "precio_unitario": 28800, "factor_presentacion": 24,
        "presentacion_id": pres["id"], "presentacion_nombre": "Canastilla"}])

    app, ventana = _ventana()
    from interfaz.dialogos.inventario import DialogoProducto

    d = DialogoProducto(ventana.servicio, pc.listar_dict()[0], ventana)
    d.nombre.setText("Gaseosa Cola 1.5L")
    AVISOS.clear()
    d._guardar()
    asentar()
    revisar(d.result() == 1 and not [a for a in AVISOS if a[0] in ("aviso", "error")],
            f"guardar el producto desde la pantalla funciona ({AVISOS[-1:]})")
    revisar(pc.listar_dict()[0]["nombre"] == "Gaseosa Cola 1.5L", "y el nombre quedo cambiado")
    revisar(len(pc.listar_dict()[0]["presentaciones"]) == 1, "con su presentacion intacta")
    revisar(not ERRORES, f"sin errores ({ERRORES[:2]})")
    ventana.close()
    asentar()


ESCENARIOS = {
    "g1": ("G1  Todos los apartados abren sin errores ni congelarse", escenario_g1),
    "g2": ("G2  Venta completa desde la pantalla (con doble clic)", escenario_g2),
    "g5": ("G5  Editar un producto ya vendido desde la pantalla", escenario_g5),
}

if __name__ == "__main__":
    arnes.ejecutar(__file__, ESCENARIOS, "INTERFAZ - pantallas y dialogos (modo offscreen)")
