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
from _arnes import arrancar_base, revisar

AVISOS: list[tuple[str, str, str]] = []     # (tipo, titulo, texto) de cada QMessageBox
ORIGINALES: dict = {}                       # los metodos reales de Mensaje, antes de sustituirlos
ERRORES: list[str] = []                     # excepciones no atrapadas y tareas de fondo que fallaron


def _preparar_qt():
    """QApplication, tema, avisos automaticos y captura de errores."""
    from PySide6.QtWidgets import QApplication

    from interfaz.dialogos.mensaje import Mensaje

    app = QApplication.instance() or QApplication(sys.argv)
    from interfaz import tema
    tema.aplicar(app)
    for nombre in ("information", "warning", "critical", "question", "opciones"):
        ORIGINALES.setdefault(nombre, getattr(Mensaje, nombre))          # los de verdad, para probarlos aparte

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

    Mensaje.information = respuesta("info", Mensaje.StandardButton.Ok)
    Mensaje.warning = respuesta("aviso", Mensaje.StandardButton.Ok)
    Mensaje.critical = respuesta("error", Mensaje.StandardButton.Ok)
    Mensaje.question = respuesta("pregunta", Mensaje.StandardButton.Yes)
    Mensaje.opciones = respuesta("opciones", "")       # «¿ver la factura?», «¿el recibo?»: se contesta que no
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


# ============================================================ G3
def escenario_g3():
    """El dialogo de devolucion: vista previa del dinero, motivo obligatorio y confirmacion."""
    arrancar_base()
    from controllers.cliente_controller import ClienteController
    from controllers.deuda_controller import DeudaController
    from controllers.producto_controller import ProductoController
    from controllers.venta_controller import VentaController

    ProductoController().crear("A", "Arroz", 1000, 100, "unidad", 1, None, None, [])
    prod = ProductoController().listar_dict()[0]
    cli = ClienteController().crear({"nombre": "Ana", "telefono": "300"})["id"]
    v = VentaController().crear_venta_directa(cli, 4000, 0, [
        {"producto_id": prod["id"], "cantidad": 10, "precio_unitario": 1000, "factor_presentacion": 1}])     # debe 6.000
    _preparar_qt()
    from interfaz.dialogos.devolucion import DialogoDevolucion

    d = DialogoDevolucion(v["venta_id"])
    revisar("0001" in d._titulo.text() and "Ana" in d._titulo.text(), f"el titulo identifica la factura ({d._titulo.text()})")
    revisar(d._tabla.rowCount() == 1 and len(d._spins) == 1, "una fila por producto vendido")
    revisar(not d._ok.isEnabled(), "sin elegir nada, el boton esta desactivado")
    d._spins[0].setValue(8)
    revisar(not d._ok.isEnabled(), "sin motivo, sigue desactivado")
    d._motivo.setText("no le gusto")
    revisar(d._ok.isEnabled(), "con cantidad y motivo se activa")
    revisar("8.000" in d._resumen.text() and "6.000" in d._resumen.text() and "2.000" in d._resumen.text(),
            f"la vista previa dice: devuelve 8.000, 6.000 bajan la deuda y 2.000 hay que devolver ({d._resumen.text()[:140]})")
    d._poner_todo()
    revisar(d._spins[0].value() == 10, "«Devolver todo lo que falta» pone 10")
    d._spins[0].setValue(4)
    d._danado.setChecked(False)
    d._confirmar()
    revisar(d.resultado and d.resultado["ok"] and abs(d.resultado["valor"] - 4000) < 0.01, f"se registra la devolucion ({d.resultado})")
    revisar(d.result() == 1, "el dialogo se cierra aceptado")
    revisar(any(a[0] == "pregunta" for a in AVISOS) and any("0002" in a[2] for a in AVISOS if a[0] == "info"),
            "pidio confirmacion y aviso el numero de la devolucion")
    from controllers.dashboard_controller import DashboardController

    revisar(abs(DeudaController().listar_deudores()[0]["monto"] - 2000) < 0.01, "la deuda bajo de 6.000 a 2.000")
    revisar(DashboardController().resumen()["devuelto_mes"]["monto"] == 4000, "el dashboard muestra 4.000 devueltos")

    # una venta ya anulada: el dialogo no deja devolver nada mas
    d2 = DialogoDevolucion(v["venta_id"])
    d2._poner_todo()
    d2._motivo.setText("el resto")
    d2._confirmar()
    d3 = DialogoDevolucion(v["venta_id"])
    revisar("ANULADA" in d3._titulo.text() and not d3._todo.isEnabled(), "una venta ya anulada se ve como anulada y no ofrece devolver")
    revisar(not ERRORES, f"sin errores ({ERRORES[:2]})")


# ============================================================ G4
def escenario_g4():
    """Facturas: el pendiente, el pie y la accion de devolver se ven bien en la pantalla."""
    arrancar_base()
    from controllers.cliente_controller import ClienteController
    from controllers.deuda_controller import DeudaController
    from controllers.devolucion_controller import DevolucionController
    from controllers.producto_controller import ProductoController
    from controllers.venta_controller import VentaController

    ProductoController().crear("A", "Arroz", 1000, 100, "unidad", 1, None, None, [])
    prod = ProductoController().listar_dict()[0]
    cli = ClienteController().crear({"nombre": "Ana", "telefono": "300"})["id"]
    v = VentaController().crear_venta_directa(cli, 4000, 0, [
        {"producto_id": prod["id"], "cantidad": 10, "precio_unitario": 1000, "factor_presentacion": 1}])
    DeudaController().registrar_abono_general(cli, 2000)
    DevolucionController().devolver(v["venta_id"], [
        {"venta_detalle_id": DevolucionController().disponible(v["venta_id"])["lineas"][0]["venta_detalle_id"], "cantidad": 1}], "x")

    app, ventana = _ventana()
    ventana.mostrar("facturas")
    pagina = ventana.paginas.currentWidget()
    revisar(esperar(lambda: len(pagina.tabla._todo) == 2), f"la tabla muestra la venta y la devolucion ({len(pagina.tabla._todo)})")
    venta = next(f for f in pagina.tabla._todo if f["tipo"] == "venta")
    revisar(abs(venta["pendiente"] - 3000) < 0.01, f"la factura dice que quedan 3.000 (6.000 - 2.000 de abono - 1.000 devuelto) ({venta['pendiente']})")
    pie = pagina._texto_resumen(pagina.tabla._todo)
    revisar("10.000 facturado" in pie and "1.000 devuelto" in pie and "3.000 sin cobrar" in pie,
            f"el pie separa facturado, devuelto y sin cobrar ({pie})")
    revisar(any("Devolver" in texto for texto, _ in pagina._barra.acciones()), "la barra de acciones ofrece devolver o anular")

    dev = next(f for f in pagina.tabla._todo if f["tipo"] == "devolucion")
    AVISOS.clear()
    pagina._devolver(dev)
    revisar(AVISOS and AVISOS[-1][0] == "info" and "Solo se puede" in AVISOS[-1][2],
            "intentar devolver una devolucion avisa en vez de abrir el dialogo")
    # imprimir una devolucion: mensaje claro, no excepcion
    AVISOS.clear()
    pagina._documento(dev, imprimir=True)
    asentar()
    revisar(any("no se puede imprimir" in a[2] or "todavía no se puede imprimir" in a[2] for a in AVISOS),
            f"imprimir una devolucion explica que aun no hay formato ({AVISOS[-1:] })")
    revisar(not ERRORES, f"sin errores ({ERRORES[:2]})")
    ventana.close()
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


# ============================================================ G6
def escenario_g6():
    """Las tareas de fondo trabajan fuera del hilo de la interfaz y entregan el resultado DENTRO de el."""
    arrancar_base()
    import threading

    _preparar_qt()
    from PySide6.QtCore import QObject, QThread
    from PySide6.QtWidgets import QApplication

    from interfaz.servicio_datos import ServicioDatos

    servicio = ServicioDatos(QObject())
    principal = QThread.currentThread()
    hilo_principal = threading.get_ident()
    visto = {}

    def trabajo(x):
        visto["trabajo"] = threading.get_ident()
        return x * 2

    servicio.ejecutar(trabajo, 21, al_terminar=lambda r: visto.update(resultado=r, callback=threading.get_ident(),
                                                                    qt_es_principal=QThread.currentThread() == principal))
    revisar(esperar(lambda: "callback" in visto), "la tarea termina y entrega el resultado")
    revisar(visto.get("resultado") == 42, "con el valor correcto")
    revisar(visto.get("trabajo") != hilo_principal, "el trabajo corrio en otro hilo (no congela la ventana)")
    revisar(visto.get("callback") == hilo_principal and visto.get("qt_es_principal"),
            "y el resultado se entrega en el hilo de la interfaz (seguro para tocar widgets)")

    # una tarea que falla: mensaje amable en el hilo de la interfaz, detalle al registro, y el servicio sigue
    fallos = {}
    servicio.ejecutar(lambda: 1 / 0, al_terminar=lambda r: fallos.update(extra=True),
                      al_fallar=lambda m: fallos.update(mensaje=m, hilo=threading.get_ident()))
    revisar(esperar(lambda: "mensaje" in fallos), "una tarea que falla avisa")
    revisar("registro" in fallos.get("mensaje", "") and "division" not in fallos.get("mensaje", "").lower()
            and fallos.get("hilo") == hilo_principal,
            f"con un mensaje que no asusta, en el hilo de la interfaz ({fallos.get('mensaje', '')[:60]})")
    revisar("extra" not in fallos, "y no llama al callback de exito")
    ERRORES.clear()                                    # el registro de ese fallo esperado no cuenta
    otra = {}
    servicio.ejecutar(lambda: "sigue funcionando", al_terminar=lambda r: otra.update(r=r))
    revisar(esperar(lambda: "r" in otra) and otra["r"] == "sigue funcionando", "despues de un fallo el servicio sigue atendiendo")

    # cache: la 2.a vez no vuelve a la base hasta que se invalida
    llamadas = []
    servicio.ejecutar_cacheado("clave", lambda: llamadas.append(1) or [1, 2], al_terminar=lambda r: None)
    esperar(lambda: len(llamadas) == 1)
    asentar()
    entregado = {}
    servicio.ejecutar_cacheado("clave", lambda: llamadas.append(1) or [9], al_terminar=lambda r: entregado.update(r=r))
    revisar(esperar(lambda: "r" in entregado) and entregado["r"] == [1, 2] and len(llamadas) == 1,
            "lo cacheado se entrega sin volver a consultar")
    servicio.cache.invalidar("clave")
    servicio.ejecutar_cacheado("clave", lambda: llamadas.append(1) or [9], al_terminar=lambda r: entregado.update(r2=r))
    revisar(esperar(lambda: "r2" in entregado) and entregado["r2"] == [9] and len(llamadas) == 2, "y al invalidar vuelve a consultar")
    revisar(servicio.esperar_a_que_termine_todo(5000), "al cerrar no quedan hilos vivos")
    QApplication.processEvents()


ESCENARIOS = {
    "g1": ("G1  Todos los apartados abren sin errores ni congelarse", escenario_g1),
    "g2": ("G2  Venta completa desde la pantalla (con doble clic)", escenario_g2),
    "g3": ("G3  Dialogo de devolucion", escenario_g3),
    "g4": ("G4  Facturas: pendiente, pie y acciones", escenario_g4),
    "g5": ("G5  Editar un producto ya vendido desde la pantalla", escenario_g5),
    "g6": ("G6  Hilos de fondo: trabajo fuera, resultado dentro del hilo de la interfaz", escenario_g6),
}

if __name__ == "__main__":
    arnes.ejecutar(__file__, ESCENARIOS, "INTERFAZ - pantallas y dialogos (modo offscreen)")
