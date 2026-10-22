"""Funcionalidad de punta a punta, manejando la interfaz como lo haria el dueno de la tienda.

    venv\\Scripts\\python tests\\funcional.py

Cada escenario recorre un dia de trabajo usando SOLO pantallas y dialogos (no los
controladores): crear producto, meter mercancia, registrar un cliente, vender a credito,
cobrar un abono, devolver, anotar en la caja. Despues se comprueba en la base que cada
cifra quedo donde debia. Los dialogos modales se contestan con un "guion": una funcion
que llena los campos y pulsa Guardar, igual que una persona. Si aparece un dialogo que
ningun guion espera, la prueba falla (no se queda esperando).

Ademas deja una captura PNG de cada pantalla con datos en la carpeta indicada por
DM_CAPTURAS (si existe), para mirar el aspecto.

LO QUE ESTO NO VERIFICA: la impresion real ni la vista previa en PDF.
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"

import _arnes as arnes
from _arnes import arrancar_base, casi, revisar

_ruta = Path(__file__).with_name("interfaz.py")
_spec = importlib.util.spec_from_file_location("dm_tests_interfaz", _ruta)
ui = importlib.util.module_from_spec(_spec)
sys.modules["dm_tests_interfaz"] = ui
_spec.loader.exec_module(ui)

GUIONES: list = []
EXEC_REAL: dict = {}


def _instalar_guiones() -> None:
    """QDialog.exec() ejecuta el siguiente guion en vez de abrir una ventana que espere."""
    from PySide6.QtWidgets import QDialog

    EXEC_REAL.setdefault("exec", QDialog.exec)

    def _exec(self):
        if not GUIONES:
            raise AssertionError(f"aparecio un dialogo que ninguna prueba esperaba: {type(self).__name__}")
        GUIONES.pop(0)(self)
        return self.result()

    QDialog.exec = _exec


def responder_preguntas(si: bool) -> None:
    from interfaz.dialogos.mensaje import Mensaje

    boton = Mensaje.StandardButton.Yes if si else Mensaje.StandardButton.No
    Mensaje.question = staticmethod(lambda *a, **k: (ui.AVISOS.append(("pregunta", *[x for x in a if isinstance(x, str)][:2])) or boton))


def captura(ventana, nombre: str) -> None:
    carpeta = os.environ.get("DM_CAPTURAS")
    if carpeta:
        Path(carpeta).mkdir(parents=True, exist_ok=True)
        ventana.grab().save(str(Path(carpeta) / f"{nombre}.png"))


def _clientes() -> list[tuple[int, str]]:
    from controllers.cliente_controller import ClienteController

    return [(c.id, c.nombre) for c in ClienteController().listar()]


def _abrir():
    arrancar_base()
    app, v = ui._ventana()
    _instalar_guiones()
    responder_preguntas(True)
    return app, v


def _pagina(v, clave: str):
    v.mostrar(clave)
    ui.asentar()
    return v.paginas.currentWidget()


def _sin_avisos_de_error(contexto: str) -> None:
    malos = [a for a in ui.AVISOS if a[0] in ("aviso", "error")]
    revisar(not malos, f"{contexto}: sin avisos de error al usuario ({malos[:2]})")
    revisar(not ui.ERRORES, f"{contexto}: sin excepciones ni tareas fallidas ({ui.ERRORES[:2]})")


# ============================================================ H1
def escenario_h1():
    """Un dia completo: producto, mercancia, cliente, venta a credito, abono, devolucion y caja."""
    app, v = _abrir()

    # --- Inventario: crear el producto desde el dialogo
    inv = _pagina(v, "inventario")

    def nuevo_producto(d):
        d.codigo.setText("ARR")
        d.nombre.setText("Arroz Diana 500 g")
        d.precio.setValue(3800)
        d.unidad.setCurrentIndex(max(0, d.unidad.findText("unidad")))
        d.minimo.setValue(5)
        d.stock_inicial.setValue(10)
        d._guardar()

    GUIONES.append(nuevo_producto)
    inv._nuevo()
    ui.asentar()
    from controllers.producto_controller import ProductoController

    prods = ProductoController().listar_dict()
    revisar(len(prods) == 1 and prods[0]["nombre"] == "Arroz Diana 500 g" and prods[0]["stock"] == 10,
            f"el producto creado desde la pantalla queda con su stock inicial ({[(p['nombre'], p['stock']) for p in prods]})")
    arroz = prods[0]

    # --- entra mercancia (+20) y se ajusta al conteo real (28)
    def ingreso(d):
        d.cantidad.setValue(20)
        d.motivo.setPlainText("compra a proveedor")
        d._registrar()

    GUIONES.append(ingreso)
    inv._ingreso(arroz)
    arroz = ProductoController().listar_dict()[0]
    revisar(arroz["stock"] == 30, f"entran 20 y el stock es 30 ({arroz['stock']})")

    def ajuste(d):
        d.cantidad.setValue(28)
        d.motivo.setPlainText("conteo del sabado")
        d._registrar()

    GUIONES.append(ajuste)
    inv._ajuste(arroz)
    arroz = ProductoController().listar_dict()[0]
    revisar(arroz["stock"] == 28, f"el ajuste al conteo deja el stock en 28 ({arroz['stock']})")
    from controllers.inventario_controller import InventarioController

    movs = InventarioController().listar_movimientos(arroz["id"])
    revisar(len(movs) >= 3, f"y el libro de movimientos tiene saldo inicial, entrada y ajuste ({len(movs)})")
    captura(v, "inventario")

    # --- Clientes: registrar a Ana
    cli_pag = _pagina(v, "clientes")

    def nuevo_cliente(d):
        d.nombre.setText("Ana Perez")
        d.telefono.setText("3001234567")
        d._guardar()

    GUIONES.append(nuevo_cliente)
    cli_pag._nuevo()
    ui.asentar()
    revisar(any(n == "Ana Perez" for _, n in _clientes()), "el cliente creado desde la pantalla existe")
    ana_id = next(i for i, n in _clientes() if n == "Ana Perez")
    captura(v, "clientes")

    # --- Vender: 5 arroces a credito (paga 10.000, debe 9.000)
    ven = _pagina(v, "vender")
    revisar(ui.esperar(lambda: len(ven._catalogo) == 1 and ven._clientes_cargados), "Vender carga catalogo y clientes")
    ven._cambiar_modo("cliente")
    ven._poblar_combo_cliente()
    ven._cliente.setCurrentIndex(ven._cliente.findData(ana_id))
    revisar(ven._cliente.currentData() == ana_id, "se elige a Ana en la lista de clientes")
    ven._agregar(ven._catalogo[0])
    ven._lineas[0].cant.setValue(5)
    ven._efectivo.setValue(10000)
    revisar(ven._total() == 19000, f"el total es 19.000 ({ven._total()})")
    captura(v, "vender_credito")
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    QTest.mouseClick(ven._btn_cobrar, Qt.MouseButton.LeftButton)
    ui.asentar()

    from controllers.deuda_controller import DeudaController

    deudores = DeudaController().listar_deudores()
    revisar(len(deudores) == 1 and casi(deudores[0]["monto"], 9000, 0.5), f"Ana queda debiendo 9.000 ({deudores})")
    revisar(ProductoController().listar_dict()[0]["stock"] == 23, "el stock baja de 28 a 23")

    # --- Fiado: Ana abona 4.000 desde el abono rapido
    responder_preguntas(False)                        # no pedir el recibo (necesita el motor de PDF)
    fia = _pagina(v, "fiado")

    def abono(d):
        d.monto.setValue(4000)
        d.accept()

    GUIONES.append(abono)
    fia._abono_rapido(DeudaController().listar_deudores()[0])
    ui.asentar()
    d = DeudaController().listar_deudores()
    revisar(len(d) == 1 and casi(d[0]["monto"], 5000, 0.5), f"tras abonar 4.000 debe 5.000 ({d})")
    captura(v, "fiado")

    # --- Facturas: devolver 2 arroces (7.600): paga los 5.000 de deuda y 2.600 se reembolsan
    responder_preguntas(True)
    fac = _pagina(v, "facturas")
    ui.esperar(lambda: len(fac.tabla._todo) >= 1)
    venta = next(f for f in fac.tabla._todo if f["tipo"] == "venta")
    revisar(casi(venta["pendiente"], 5000, 0.5), f"la factura muestra 5.000 pendientes ({venta['pendiente']})")

    def devolver(dlg):
        revisar(ui.esperar(lambda: len(dlg._spins) == 1), "el dialogo de devolucion carga las lineas de la venta")
        dlg._spins[0].setValue(2)
        dlg._motivo.setText("empaque roto")
        dlg._danado.setChecked(False)
        dlg._confirmar()

    GUIONES.append(devolver)
    fac._devolver(venta)
    ui.asentar()
    revisar(DeudaController().listar_deudores() == [], "la devolucion borra la deuda de Ana")
    revisar(ProductoController().listar_dict()[0]["stock"] == 25, "y el arroz devuelto vuelve al inventario (23 + 2 = 25)")
    from database.db import SessionLocal
    from models.devolucion import Devolucion

    with SessionLocal() as s:
        devs = s.query(Devolucion).all()
        revisar(len(devs) == 1 and casi(devs[0].valor, 7600, 0.5), "queda UNA devolucion de 7.600")
        revisar(casi(devs[0].aplicado_a_deuda, 5000, 0.5) and casi(devs[0].reembolso, 2600, 0.5),
                f"5.000 bajan la deuda y 2.600 son reembolso ({devs[0].aplicado_a_deuda}, {devs[0].reembolso})")
    fac.refrescar()
    ui.asentar()
    captura(v, "facturas")

    # --- Caja: anotar la salida del reembolso
    caj = _pagina(v, "caja")

    def reembolso_caja(dlg):
        dlg.concepto.setText("Reembolso a Ana por devolucion")
        dlg.monto.setValue(2600)
        dlg._guardar()

    GUIONES.append(reembolso_caja)
    caj._nuevo("sale")
    ui.asentar()
    from controllers.caja_controller import CajaController

    ap = CajaController().listar()
    revisar(len(ap) == 1 and ap[0]["tipo"] == "sale" and casi(ap[0]["monto"], 2600, 0.5), f"el apunte queda en la libreta ({ap})")
    captura(v, "caja")

    # --- Historial y panel de inicio muestran lo ocurrido
    _pagina(v, "historial")
    captura(v, "historial")
    _pagina(v, "inicio")
    captura(v, "inicio")
    from controllers.dashboard_controller import DashboardController

    r = DashboardController().resumen()
    revisar(r["devuelto_mes"]["monto"] == 7600, f"el panel muestra 7.600 devueltos ({r['devuelto_mes']})")
    revisar(not GUIONES, f"se usaron todos los dialogos esperados (sobran {len(GUIONES)})")
    _sin_avisos_de_error("el dia completo")
    v.close()
    ui.asentar()


# ============================================================ H2
def escenario_h2():
    """Datos malos o incompletos en los dialogos: avisa con claridad y NO guarda nada."""
    app, v = _abrir()
    from controllers.producto_controller import ProductoController

    ProductoController().crear("DUP", "Existente", 1000, 5, "unidad", 1, None, None, [])
    antes_prod = len(ProductoController().listar_dict())

    inv = _pagina(v, "inventario")

    def sin_nombre(d):
        d.codigo.setText("X1")
        d.nombre.setText("   ")
        d.precio.setValue(500)
        d._guardar()
        d.reject()

    def codigo_repetido(d):
        d.codigo.setText("DUP")
        d.nombre.setText("Otro producto")
        d.precio.setValue(500)
        d._guardar()
        d.reject()

    ui.AVISOS.clear()
    GUIONES.extend([sin_nombre, codigo_repetido])
    inv._nuevo()
    avisos1 = list(ui.AVISOS)
    inv._nuevo()
    avisos2 = list(ui.AVISOS)[len(avisos1):]
    revisar(any(a[0] == "aviso" for a in avisos1), f"producto sin nombre: avisa ({avisos1[:1]})")
    revisar(any(a[0] == "aviso" for a in avisos2), f"codigo repetido: avisa ({avisos2[:1]})")
    revisar(len(ProductoController().listar_dict()) == antes_prod, "y no se guardo ninguno de los dos")

    cli = _pagina(v, "clientes")
    ui.AVISOS.clear()

    def sin_telefono(d):
        d.nombre.setText("Sin Telefono")
        d._guardar()
        d.reject()

    def reparto_sin_direccion(d):
        d.nombre.setText("Reparto")
        d.telefono.setText("300")
        d.es_reparto.setChecked(True)
        d._guardar()
        d.reject()

    GUIONES.extend([sin_telefono, reparto_sin_direccion])
    cli._nuevo()
    cli._nuevo()
    revisar(len([a for a in ui.AVISOS if a[0] == "aviso"]) == 2, f"cliente sin telefono y reparto sin direccion avisan ({ui.AVISOS[:2]})")
    nombres = [n for _, n in _clientes()]
    revisar("Sin Telefono" not in nombres and "Reparto" not in nombres, "y no se creo ningun cliente")

    # vender a credito sin elegir cliente
    ven = _pagina(v, "vender")
    ui.esperar(lambda: ven._clientes_cargados and len(ven._catalogo) >= 1)
    ven._agregar(ven._catalogo[0])
    ven._efectivo.setValue(0)
    ui.AVISOS.clear()
    ven._cobrar()
    ui.asentar()
    from database.db import SessionLocal
    from models.venta import Venta

    with SessionLocal() as s:
        revisar(s.query(Venta).count() == 0, "deber sin elegir cliente: no registra la venta")
    revisar(any(a[0] == "info" for a in ui.AVISOS), f"y explica que falta el cliente ({ui.AVISOS[:1]})")

    # caja: apunte sin concepto
    caj = _pagina(v, "caja")
    ui.AVISOS.clear()

    def sin_concepto(d):
        d.concepto.setText("")
        d.monto.setValue(100)
        d._guardar()
        d.reject()

    GUIONES.append(sin_concepto)
    caj._nuevo("entra")
    from controllers.caja_controller import CajaController

    revisar(CajaController().listar() == [] and any(a[0] == "aviso" for a in ui.AVISOS), "apunte sin concepto: avisa y no se guarda")
    revisar(not GUIONES, f"se usaron todos los dialogos esperados (sobran {len(GUIONES)})")
    revisar(not ui.ERRORES, f"sin excepciones ({ui.ERRORES[:2]})")
    v.close()
    ui.asentar()


# ============================================================ H3
def escenario_h3():
    """Borrar: lo que tiene historial se protege y lo que no, se borra."""
    app, v = _abrir()
    from controllers.cliente_controller import ClienteController
    from controllers.producto_controller import ProductoController
    from controllers.venta_controller import VentaController

    pc = ProductoController()
    pc.crear("V", "Vendido", 1000, 50, "unidad", 1, None, None, [])
    pc.crear("L", "Libre", 1000, 50, "unidad", 1, None, None, [])
    deudor = ClienteController().crear({"nombre": "Con Deuda", "telefono": "1"})["id"]
    libre = ClienteController().crear({"nombre": "Sin Nada", "telefono": "2"})["id"]
    vendido = next(p for p in pc.listar_dict() if p["codigo"] == "V")
    VentaController().crear_venta_directa(deudor, 0, 0, [
        {"producto_id": vendido["id"], "cantidad": 3, "precio_unitario": 1000, "factor_presentacion": 1}])

    cli = _pagina(v, "clientes")
    ui.AVISOS.clear()
    cli._borrar({"id": deudor, "nombre": "Con Deuda"})
    ui.asentar()
    revisar(any(a[0] == "aviso" for a in ui.AVISOS), f"borrar a quien debe: se protege y explica ({ui.AVISOS[-1:]})")
    cli._borrar({"id": libre, "nombre": "Sin Nada"})
    ui.asentar()
    ids = [i for i, _ in _clientes()]
    revisar(deudor in ids and libre not in ids, "el deudor sigue y el cliente sin historial se borro")

    inv = _pagina(v, "inventario")
    ui.AVISOS.clear()
    inv._borrar(vendido)
    ui.asentar()
    revisar(any(a[0] == "aviso" for a in ui.AVISOS) and any(p["codigo"] == "V" for p in pc.listar_dict()),
            "borrar un producto ya vendido: se protege")
    libre_p = next(p for p in pc.listar_dict() if p["codigo"] == "L")
    inv._borrar(libre_p)
    ui.asentar()
    revisar(not any(p["codigo"] == "L" for p in pc.listar_dict()), "el producto sin ventas se borra")

    responder_preguntas(False)
    inv._borrar(next(p for p in pc.listar_dict() if p["codigo"] == "V"))
    revisar(any(p["codigo"] == "V" for p in pc.listar_dict()), "contestar «No» a la pregunta no borra nada")
    revisar(not ui.ERRORES, f"sin excepciones ({ui.ERRORES[:2]})")
    v.close()
    ui.asentar()


# ============================================================ H4
def escenario_h4():
    """Dos avisos verdes separados en el tiempo: el segundo no falla porque el primero ya desaparecio."""
    app, v = _abrir()
    v.avisar("Primer aviso", "ok")
    # el aviso dura 3,2 s y se desvanece; se acorta para no esperar tanto
    for w in list(v._gestor_avisos._vivos):
        w._desaparecer()
    ui.esperar(lambda: False, 0.6)                   # deja correr el desvanecido y el deleteLater
    ui.asentar()
    try:
        v.avisar("Segundo aviso", "ok")
        fallo = None
    except RuntimeError as e:
        fallo = str(e)
    revisar(fallo is None, f"un aviso nuevo despues de que el anterior desaparecio no revienta ({fallo})")
    revisar(len(v._gestor_avisos._vivos) == 1, f"y la lista solo conserva el aviso vivo ({len(v._gestor_avisos._vivos)})")
    v.close()
    ui.asentar()


# ============================================================ H5
def escenario_h5():
    """Varios avisos a la vez se apilan sin taparse entre si (ni quedar fuera de la ventana)."""
    app, v = _abrir()
    v.resize(1180, 760)
    for i in range(4):
        v.avisar(f"Aviso numero {i + 1} con un texto un poco largo para que ocupe mas de una linea", "ok")
    ui.esperar(lambda: False, 0.5)                    # que terminen de moverse
    vivos = [w for w in v._gestor_avisos._vivos if w.isVisible()]
    revisar(len(vivos) == 3, f"de 4 avisos seguidos quedan 3 a la vista (el mas viejo se retira) ({len(vivos)})")
    cajas = [w.geometry() for w in vivos]
    choques = [(i, j) for i in range(len(cajas)) for j in range(i + 1, len(cajas)) if cajas[i].intersects(cajas[j])]
    revisar(not choques, f"ningun aviso tapa a otro ({choques})")
    revisar(all(c.top() >= 0 for c in cajas), f"y todos caben dentro de la ventana (el mas alto empieza en y={min(c.top() for c in cajas)})")
    v.close()
    ui.asentar()


# ============================================================ H6
def escenario_h6():
    """Configuracion > «Ver como salen las impresiones»: cada documento se ve con la tienda VACIA."""
    app, v = _abrir()
    from controllers.cliente_controller import ClienteController
    from controllers.deuda_controller import DeudaController
    from controllers.producto_controller import ProductoController
    from controllers.recibo_controller import ReciboController
    from controllers.venta_controller import VentaController
    from database.db import SessionLocal
    from interfaz import muestras_impresion as mi
    from models.recibo import Recibo
    from models.venta import Venta

    conf = _pagina(v, "configuracion")
    revisar(set(conf._botones_muestra) == {c for c, _, _ in mi.DOCUMENTOS} and len(mi.DOCUMENTOS) == 6,
            f"la pantalla ofrece un boton por documento ({sorted(conf._botones_muestra)})")

    def _estado():
        with SessionLocal() as s:
            return s.query(Venta).count(), s.query(Recibo).count()

    antes = _estado()
    vistas = {}

    def guion(dlg):
        from PySide6.QtPdf import QPdfDocument

        doc = QPdfDocument()
        doc.load(dlg._ruta)
        vistas[len(vistas)] = (Path(dlg._ruta).exists(), doc.pageCount(), dlg.windowTitle())

    for clave, _, _ in mi.DOCUMENTOS:
        GUIONES.append(guion)
        n = len(vistas)
        conf._botones_muestra[clave].click()
        revisar(ui.esperar(lambda n=n: len(vistas) > n, 60), f"«{clave}»: se abre la vista previa con la base vacia")
        ui.asentar()
    revisar(all(ok and paginas >= 1 for ok, paginas, _ in vistas.values()),
            f"los 6 PDF existen y tienen paginas ({list(vistas.values())})")
    revisar(_estado() == antes == (0, 0), f"ver ejemplos no guarda ventas ni gasta numeros de recibo ({antes} -> {_estado()})")
    revisar(not GUIONES, "no sobro ni falto ningun dialogo")

    # el ejemplo tiene EXACTAMENTE los campos que la factura y el recibo reales
    pc = ProductoController()
    pc.crear("A", "Arroz", 1000, 50, "unidad", 1, None, None, [])
    cli = ClienteController().crear({"nombre": "Ana", "telefono": "300"})["id"]
    real = VentaController().crear_venta_directa(cli, 1000, 0, [
        {"producto_id": pc.listar_dict()[0]["id"], "cantidad": 3, "precio_unitario": 1000, "factor_presentacion": 1}])
    f_real = VentaController().datos_factura(real["venta_id"])
    f_ej = mi.datos_factura_ejemplo()
    revisar(set(f_real) == set(f_ej) and set(f_real["cliente"]) == set(f_ej["cliente"])
            and set(f_real["items"][0]) == set(f_ej["items"][0]) and set(f_real["fecha"]) == set(f_ej["fecha"]),
            f"la factura de ejemplo tiene los mismos campos que una real (sobran {set(f_ej) ^ set(f_real)})")
    abono = DeudaController().registrar_abono_general(cli, 500)
    r_real = ReciboController().datos_abono_cliente(abono["abono_id"])
    r_ej = mi.datos_recibo_ejemplo()
    revisar(set(r_real) == set(r_ej) and set(r_real["abonos"][0]) == set(r_ej["abonos"][0]),
            f"el recibo de ejemplo tiene los mismos campos que uno real ({set(r_ej) ^ set(r_real)})")
    revisar(f_ej["consecutivo"] == "0000" and r_ej["consecutivo"] == "0000" and "ejemplo" in f_ej["cliente"]["nombre"].lower(),
            "y se nota que es un ejemplo (numero 0000, cliente de ejemplo)")
    _sin_avisos_de_error("vista previa de ejemplos")
    v.close()
    ui.asentar()


# ============================================================ H7
def escenario_h7():
    """Imprimir o exportar sin nada que imprimir: aviso flotante con instrucciones, sin cuadro de Windows."""
    app, v = _abrir()
    casos = [
        ("clientes", "_imprimir_lista", "clientes"),
        ("facturas", "_imprimir_lista", "Desde / hasta"),
        ("facturas", "_exportar_lote", "guardar en PDF"),
        ("inventario", "_imprimir_bajo_stock", "no hace falta pedir"),
        ("pedidos", "_imprimir_lista", "pedidos"),
    ]
    for pagina_id, metodo, texto in casos:
        pag = _pagina(v, pagina_id)
        ui.AVISOS.clear()
        for w in list(v._gestor_avisos._vivos):
            w.hide()
        getattr(pag, metodo)()
        ui.asentar()
        flotantes = [w.text() for w in v._gestor_avisos._vivos if w.isVisible()]
        revisar(not ui.AVISOS, f"{pagina_id}.{metodo}: no abre ningun cuadro de Windows ({ui.AVISOS[:1]})")
        revisar(len(flotantes) == 1 and texto in flotantes[0],
                f"{pagina_id}.{metodo}: muestra un aviso flotante que explica que hacer ({flotantes})")
    revisar(not ui.ERRORES, f"sin excepciones ({ui.ERRORES[:2]})")
    v.close()
    ui.asentar()


# ============================================================ H8
def _contestar(texto_boton: str | None):
    """Dentro de 50 ms hace clic en el boton con ese texto del cuadro abierto (o pulsa Esc si es None)."""
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication, QPushButton

    def hacer():
        d = QApplication.activeModalWidget()
        if d is None:
            QTimer.singleShot(50, hacer)
            return
        if texto_boton is None:
            d.reject()
            return
        next(b for b in d.findChildren(QPushButton) if b.text() == texto_boton).click()

    QTimer.singleShot(50, hacer)


def escenario_h8():
    """Los cuadros de mensaje de DM (los de verdad) y la linea de estado del pago en Vender."""
    app, v = _abrir()
    from PySide6.QtWidgets import QDialog

    QDialog.exec = EXEC_REAL["exec"]                  # aqui los cuadros se abren de verdad y se contestan con clics
    Y = ui.ORIGINALES
    from interfaz.dialogos.mensaje import Mensaje

    Si, No = Mensaje.StandardButton.Yes, Mensaje.StandardButton.No
    _contestar("Borrar")
    revisar(Y["question"](v, "Borrar cliente", "¿Borrar a «Ana»?") == Si, "borrar: el boton rojo «Borrar» confirma")
    _contestar("Cancelar")
    revisar(Y["question"](v, "Borrar cliente", "¿Borrar a «Ana»?") == No, "borrar: «Cancelar» no borra")
    _contestar(None)
    revisar(Y["question"](v, "Borrar cliente", "¿Borrar a «Ana»?") == No, "borrar: Esc tambien cancela (la salida segura)")
    d = Mensaje(v, "aviso", "Borrar x", "¿?", "", [("Cancelar", "normal"), ("Borrar", "peligro")], seguro=0)
    d.show()
    from PySide6.QtWidgets import QPushButton

    por_texto = {b.text(): b for b in d.findChildren(QPushButton)}
    revisar(por_texto["Cancelar"].isDefault() and not por_texto["Borrar"].isDefault(),
            "y Enter elige «Cancelar», no «Borrar»")
    revisar(por_texto["Borrar"].objectName() == "peligroLleno", "el boton de borrar es el rojo")
    d.close()
    _contestar("Sí")
    revisar(Y["question"](v, "Abono registrado", "¿Quieres el recibo?") == Si, "una pregunta normal: «Sí» confirma")
    _contestar("No")
    revisar(Y["question"](v, "Abono registrado", "¿Quieres el recibo?") == No, "y «No» dice que no")
    botones = [("No, gracias", "normal"), ("Guardar PDF", "normal"), ("Imprimir", "principal")]
    _contestar("Guardar PDF")
    revisar(Y["opciones"](v, "Recibo", "Abono registrado.", "¿Necesitas el recibo?", botones) == "Guardar PDF",
            "con varias salidas devuelve la elegida")
    _contestar(None)
    revisar(Y["opciones"](v, "Recibo", "Abono registrado.", "¿Necesitas el recibo?", botones) == "No, gracias",
            "y Esc elige «No, gracias», nunca imprime")
    _contestar("Aceptar")
    revisar(Y["warning"](v, "No se pudo guardar", "Revisa el nombre.") == Mensaje.StandardButton.Ok, "un aviso simple se cierra con Aceptar")
    d = Mensaje(v, "info", "Titulo", "Texto", "", [("Ver / imprimir la factura de esta venta ahora", "principal")])
    d.show()
    boton = d.findChildren(QPushButton)[0]
    revisar(boton.minimumWidth() >= boton.fontMetrics().boundingRect(boton.text()).width() + 40,
            "un boton con texto largo se ensancha para que el texto quepa")
    d.close()

    # --- Vender: la linea de estado del pago
    ven = _pagina(v, "vender")
    from controllers.producto_controller import ProductoController

    ProductoController().crear("A", "Arroz", 1000, 50, "unidad", 1, None, None, [])
    ven.servicio.cache.invalidar("catalogo")
    ven.al_entrar()
    ui.esperar(lambda: len(ven._catalogo) >= 1)
    revisar(not ven._lbl_estado.isVisible() or ven._lbl_estado.text() == "", "sin carrito no hay linea de estado")
    ven._agregar(ven._catalogo[0])
    ven._efectivo.setValue(1000)
    revisar("Pagado completo" in ven._lbl_estado.text(), f"pago justo: {ven._lbl_estado.text()}")
    ven._efectivo.setValue(5000)
    revisar("devuelve" in ven._lbl_estado.text() and "Revisa" not in ven._lbl_estado.text(), f"cambio normal: {ven._lbl_estado.text()}")
    ven._efectivo.setValue(1_001_000)
    revisar("Revisa el efectivo" in ven._lbl_estado.text() and tema_peligro() in ven._lbl_estado.styleSheet(),
            f"un cero de mas (cambio de 1.000.000 en una venta de 1.000) avisa en rojo: {ven._lbl_estado.text()[:60]}")
    ven._efectivo.setValue(0)
    revisar("Falta cobrar" in ven._lbl_estado.text(), f"falta plata: {ven._lbl_estado.text()[:40]}")
    revisar(not ui.ERRORES, f"sin excepciones ({ui.ERRORES[:2]})")
    v.close()
    ui.asentar()


def tema_peligro() -> str:
    from interfaz import tema

    return tema.PELIGRO


# ============================================================ H9
def _contraste(a: str, b: str) -> float:
    """Razon de contraste WCAG entre dos colores #RRGGBB (4,5 es lo minimo para leer texto normal)."""
    def luz(h: str) -> float:
        c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    la, lb = sorted((luz(a), luz(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def escenario_h9():
    """Las dos apariencias (clara y oscura): paletas completas, texto legible y la eleccion se guarda."""
    _preparar = ui._preparar_qt
    _preparar()
    from interfaz import tema

    claro, oscuro = tema._PALETAS["claro"], tema._PALETAS["oscuro"]
    revisar(set(claro) == set(oscuro), f"las dos paletas definen los mismos colores (difieren: {set(claro) ^ set(oscuro)})")
    for nombre, p in (("claro", claro), ("oscuro", oscuro)):
        pares = [
            ("texto sobre el fondo", p["TEXTO"], p["FONDO"], 7.0),
            ("texto sobre las tarjetas", p["TEXTO"], p["SUPERFICIE"], 7.0),
            ("texto suave (ayudas) sobre las tarjetas", p["TEXTO_SUAVE"], p["SUPERFICIE"], 4.5),
            ("texto suave sobre el fondo", p["TEXTO_SUAVE"], p["FONDO"], 4.5),
            ("exito sobre su fondo", p["EXITO"], p["EXITO_FONDO"], 4.5),
            ("advertencia sobre su fondo", p["ADVERTENCIA"], p["ADVERTENCIA_FONDO"], 4.5),
            ("peligro sobre su fondo", p["PELIGRO"], p["PELIGRO_FONDO"], 4.5),
            ("texto de la barra lateral", p["LATERAL_TEXTO"], p["LATERAL_FONDO"], 4.5),
            ("fila activa de la barra lateral", p["LATERAL_TEXTO_ACTIVO"], p["LATERAL_ACTIVO_FONDO"], 7.0),
            ("blanco sobre el boton principal", "#FFFFFF", p["MARCA"], 4.5),
            ("blanco sobre el boton de borrar", "#FFFFFF", p["PELIGRO_BOTON"], 4.5),
        ]
        for etiqueta, a, b, minimo in pares:
            c = _contraste(a, b)
            revisar(c >= minimo, f"{nombre}: {etiqueta} se lee (contraste {c:.1f}, minimo {minimo})")
        texto_marca = p["MARCA_CLARA"] if nombre == "oscuro" else p["MARCA_PRESION"]
        revisar(_contraste(texto_marca, p["SUPERFICIE"]) >= 4.5, f"{nombre}: los enlaces azules se leen sobre las tarjetas ({_contraste(texto_marca, p['SUPERFICIE']):.1f})")

    # la eleccion se guarda y se lee
    entorno = os.environ.pop("DM_APARIENCIA", None)
    try:
        revisar(tema.modo_guardado() == "oscuro", "sin elegir nada, DM abre en modo oscuro")
        tema.guardar_modo("oscuro")
        revisar(tema.modo_guardado() == "oscuro" and tema.ARCHIVO_APARIENCIA.read_text(encoding="utf-8") == "oscuro",
                "elegir «oscuro» queda guardado en la carpeta de datos")
        tema.guardar_modo("auto")
        revisar(tema.modo_guardado() == "auto", "y «como Windows» tambien")
        try:
            tema.guardar_modo("morado")
            invalido = False
        except ValueError:
            invalido = True
        revisar(invalido and tema.modo_guardado() == "auto", "un modo inventado se rechaza y no cambia lo guardado")
        tema.ARCHIVO_APARIENCIA.write_text("basura", encoding="utf-8")
        revisar(tema.modo_guardado() == "oscuro", "un archivo dañado se ignora (vuelve al oscuro)")
    finally:
        tema.ARCHIVO_APARIENCIA.unlink(missing_ok=True)
        if entorno is not None:
            os.environ["DM_APARIENCIA"] = entorno

    # la pantalla de Configuracion lo ofrece y lo guarda
    app, v = _abrir()
    conf = _pagina(v, "configuracion")
    revisar(set(conf._botones_apariencia) == {"claro", "oscuro", "auto"} and conf._botones_apariencia["oscuro"].isChecked(),
            "Configuracion ofrece Claro / Oscuro / Como Windows, con el actual marcado")
    from interfaz.ventana_principal import VentanaPrincipal

    conf._botones_apariencia["claro"].click()
    ui.asentar()
    nueva = VentanaPrincipal._vigente
    revisar(tema.modo_guardado() == "claro" and tema.MODO == "claro", "elegir Claro en la pantalla lo guarda y lo aplica")
    flotantes = [w.text() for w in nueva._gestor_avisos._vivos if w.isVisible()]
    revisar(len(flotantes) == 1 and "Apariencia cambiada" in flotantes[0], f"y la ventana nueva avisa que cambio ({flotantes})")
    tema.ARCHIVO_APARIENCIA.unlink(missing_ok=True)
    revisar(not ui.ERRORES, f"sin excepciones ({ui.ERRORES[:2]})")
    nueva.close()
    ui.asentar()


# ============================================================ H10
def escenario_h10():
    """La ventana completa abre y todos los apartados cargan en CADA apariencia (no solo en la de siempre)."""
    import subprocess

    raiz = str(Path(__file__).resolve().parents[1])
    lineas = [
        "import os, sys, time",
        "os.environ['QT_QPA_PLATFORM'] = 'offscreen'",
        f"sys.path.insert(0, {raiz!r})",
        "import interfaz.app",
        "from PySide6.QtWidgets import QApplication",
        "app = QApplication(sys.argv)",
        "from interfaz import tema",
        "tema.aplicar(app)",
        "from database.db import init_db",
        "init_db()",
        "from interfaz.ventana_principal import VentanaPrincipal",
        "v = VentanaPrincipal(); v.show()",
        "for pid in list(v._por_id):",
        "    v.mostrar(pid)",
        "    t = time.time()",
        "    while time.time() - t < 0.4: app.processEvents()",
        "print('MODO', tema.MODO, 'PAGINAS', len(v._por_id))",
    ]
    codigo = chr(10).join(lineas)
    for modo in ("claro", "oscuro"):
        entorno = {**os.environ, "DM_APARIENCIA": modo}
        r = subprocess.run([sys.executable, "-c", codigo], env=entorno, capture_output=True, text=True, timeout=120, check=False)
        revisar(r.returncode == 0 and f"MODO {modo}" in r.stdout and not r.stderr.strip(),
                f"modo {modo}: la ventana abre y recorre todos los apartados ({r.stdout.strip()[-40:]} {r.stderr.strip()[-120:]})")


# ============================================================ H11
def escenario_h11():
    """El diseño de las baldosas de color esta en TODA la aplicacion: cabeceras, tarjetas, diálogos y avisos."""
    app, v = _abrir()
    from PySide6.QtWidgets import QDialog

    from controllers.cliente_controller import ClienteController
    from controllers.producto_controller import ProductoController
    from controllers.venta_controller import VentaController
    from interfaz import iconos
    from interfaz.dialogos.caja import DialogoApunte
    from interfaz.dialogos.cliente import DialogoCliente, DialogoHistorialCliente
    from interfaz.dialogos.devolucion import DialogoDevolucion
    from interfaz.dialogos.fiado import DialogoAbono, DialogoFiadoCliente
    from interfaz.dialogos.inventario import DialogoMovimientos, DialogoProducto, DialogoStock
    from interfaz.dialogos.mensaje import Mensaje
    from interfaz.dialogos.pedido import DialogoPedido
    from interfaz.widgets.baldosa import Baldosa

    # cada apartado tiene su baldosa en la cabecera, con su color propio (no el gris por defecto)
    for pid in v._por_id:
        pag = _pagina(v, pid)
        revisar(pag.icono in iconos._TRAZOS and pag.icono in iconos._COLOR_BALDOSA, f"{pid}: tiene ícono y color propios ({pag.icono!r})")
        revisar(any(isinstance(w, Baldosa) and w.nombre == pag.icono for w in pag.findChildren(Baldosa)),
                f"{pid}: la cabecera muestra su baldosa")
    inicio = _pagina(v, "inicio")
    nombres = sorted(w.nombre for w in inicio.findChildren(Baldosa))
    revisar({"dinero", "fiado", "inventario", "alerta", "facturas", "tendencia"} <= set(nombres),
            f"Inicio: las tres cifras y las tres tarjetas llevan su baldosa ({nombres})")
    revisar(inicio._btn_vender.objectName() == "botonVender", "y el boton VENDER es el verde de Vender")
    conf = _pagina(v, "configuracion")
    revisar({"paleta", "imprimir", "alerta"} <= {w.nombre for w in conf.findChildren(Baldosa)}, "Configuracion: cada seccion lleva su baldosa")

    caja = _pagina(v, "caja")
    revisar({"dinero", "mas", "menos"} <= {w.nombre for w in caja.findChildren(Baldosa)}, "Caja: sus tres cifras llevan baldosa")
    revisar(v.barra.campana._btn.iconSize().width() == 28, "«Avisos» usa la misma baldosa de 28 px que las demas filas de la barra")
    # cada lista sin datos muestra la baldosa de su apartado y no solo una linea de texto
    for pid, tabla in (("caja", "tabla"), ("clientes", "tabla"), ("pedidos", "tabla"), ("historial", "tabla"), ("fiado", "tabla"),
                       ("facturas", "tabla")):
        pag = _pagina(v, pid)
        nombres = [w.nombre for w in getattr(pag, tabla)._vacio.findChildren(Baldosa)]
        revisar(nombres == [pag.icono], f"{pid}: su estado vacio muestra la baldosa «{pag.icono}» ({nombres})")
    ven = _pagina(v, "vender")
    revisar(ven._vacio.isVisible() and not ven._tabla.isVisible() and [w.nombre for w in ven._vacio.findChildren(Baldosa)] == ["vender"],
            "Vender: con el carrito vacio se ve el mensaje con su baldosa, no una tabla en blanco")

    # los dialogos
    pc = ProductoController()
    pc.crear("A", "Arroz", 3800, 20, "unidad", 5, None, None, [])
    prod = pc.listar_dict()[0]
    ana = ClienteController().crear({"nombre": "Ana", "telefono": "300"})["id"]
    venta = VentaController().crear_venta_directa(ana, 1000, 0, [
        {"producto_id": prod["id"], "cantidad": 2, "precio_unitario": 3800, "factor_presentacion": 1}])["venta_id"]
    dialogos = {
        "clientes": [DialogoCliente(None, v), DialogoHistorialCliente({"id": ana, "nombre": "Ana"}, [], v)],
        "inventario": [DialogoProducto(v.servicio, prod, v), DialogoStock(prod, "produccion", v), DialogoMovimientos(prod, [], v)],
        "caja": [DialogoApunte("entra", None, v)],
        "facturas": [DialogoDevolucion(venta, v.servicio, v)],
        "fiado": [DialogoAbono("Abono", "Ana debe", 1000, v), DialogoFiadoCliente(v.servicio, {"id": ana, "nombre": "Ana", "monto": 1000}, False, lambda: None, v)],
        "pedidos": [DialogoPedido(None, v)],
    }
    for icono, lista in dialogos.items():
        for d in lista:
            revisar(isinstance(d, QDialog) and any(isinstance(w, Baldosa) and w.nombre == icono for w in d.findChildren(Baldosa)),
                    f"{type(d).__name__}: abre con la baldosa de «{icono}» y su título")
            d.close()
    # avisos y cuadros de mensaje
    v.avisar("Listo", "ok")
    v.avisar("Ojo", "aviso")
    tipos = sorted(w.nombre for w in v._gestor_avisos._vivos[0].findChildren(Baldosa) + v._gestor_avisos._vivos[1].findChildren(Baldosa))
    revisar(tipos == ["alerta", "check"], f"los avisos flotantes llevan baldosa segun su tipo ({tipos})")
    for tipo, esperado in (("info", "info"), ("aviso", "alerta"), ("error", "error"), ("pregunta", "pregunta"), ("ok", "check")):
        m = Mensaje(v, tipo, "T", "x")
        revisar([w.nombre for w in m.findChildren(Baldosa)] == [esperado], f"cuadro de mensaje «{tipo}»: baldosa «{esperado}»")
        m.close()
    revisar(not ui.ERRORES, f"sin excepciones ({ui.ERRORES[:2]})")
    v.close()
    ui.asentar()


# ============================================================ H12
def _textos_de_estilo(ventana) -> str:
    """Todo el CSS que hay vivo: el de la aplicacion y el de cada widget de la ventana."""
    from PySide6.QtWidgets import QApplication, QWidget

    partes = [QApplication.instance().styleSheet(), ventana.styleSheet()]
    partes += [w.styleSheet() for w in ventana.findChildren(QWidget) if w.styleSheet()]
    return chr(10).join(partes).lower()


def escenario_h12():
    """Cambiar de apariencia se aplica en el momento: misma pantalla, sin cerrar DM y sin colores del modo anterior."""
    app, v = _abrir()
    from PySide6.QtWidgets import QApplication
    from shiboken6 import isValid

    from interfaz import tema
    from interfaz.dialogos.mensaje import Mensaje
    from interfaz.ventana_principal import VentanaPrincipal

    tema.recargar("oscuro")
    tema.aplicar(app)
    v.close()
    app.processEvents()
    v = VentanaPrincipal()
    v.show()
    ui.asentar()

    def exclusivos(modo: str) -> set[str]:
        """Colores que SOLO existen en la paleta de `modo` (si tambien estan en la otra, no sirven para detectar restos)."""
        otro = "claro" if modo == "oscuro" else "oscuro"
        propios = {x.lower() for x in tema._PALETAS[modo].values()}
        ajenos = {x.lower() for x in tema._PALETAS[otro].values()}
        return propios - ajenos

    def recorrer(ventana) -> str:
        for pid in list(ventana._por_id):
            ventana.mostrar(pid)
            ui.asentar()
        ventana.mostrar("vender")
        ui.asentar()
        pag = ventana.paginas.currentWidget()
        pag._estado("probando", "ok")
        pag._estado("probando", "peligro")
        ventana.avisar("Probando", "aviso")
        ventana.mostrar("configuracion")
        ui.asentar()
        return _textos_de_estilo(ventana)

    revisar(any(c in recorrer(v) for c in exclusivos("oscuro")), "el recorrido en oscuro usa colores del modo oscuro (la prueba detecta restos)")

    for destino in ("claro", "oscuro", "claro"):
        vieja = VentanaPrincipal._vigente or v
        vieja.mostrar("inventario")
        vieja.aplicar_apariencia(destino)
        nueva = VentanaPrincipal._vigente
        revisar(nueva is not vieja and nueva.isVisible() and not vieja.isVisible(), f"a {destino}: abre una ventana nueva y la vieja se oculta")
        revisar(vieja.windowOpacity() == 0.0, f"a {destino}: la vieja queda transparente antes de irse (sin animacion fantasma)")
        ui.asentar()
        revisar(ui.esperar(lambda v=vieja: not isValid(v), 5),
                f"a {destino}: Qt destruye la ventana vieja en el hilo de la interfaz (no la deja a la basura de Python)")
        revisar(tema.MODO == destino and tema.ARCHIVO_APARIENCIA.read_text(encoding="utf-8") == destino,
                f"a {destino}: el tema quedo en {tema.MODO} y la eleccion quedo guardada")
        actual = next(i for i, k in nueva._por_id.items() if k == nueva.paginas.currentIndex())
        revisar(actual == "inventario", f"a {destino}: sigue en el mismo apartado ({actual})")
        revisar(QApplication.instance().palette().window().color().name().lower() == tema._PALETAS[destino]["FONDO"].lower(),
                f"a {destino}: la paleta de la aplicacion cambio")
        css = recorrer(nueva)
        otro = "oscuro" if destino == "claro" else "claro"
        restos = sorted(c for c in exclusivos(otro) if c in css)
        revisar(not restos, f"a {destino}: ninguna pantalla conserva colores del modo {otro} ({restos[:4]})")
        m = Mensaje(nueva, "aviso", "T", "x")
        m_css = QApplication.instance().styleSheet().lower()
        revisar(tema._PALETAS[destino]["SUPERFICIE"].lower() in m_css, f"a {destino}: el cuadro de mensaje usa los colores nuevos")
        m.close()
    tema.ARCHIVO_APARIENCIA.unlink(missing_ok=True)
    revisar(not ui.ERRORES, f"sin excepciones ({ui.ERRORES[:2]})")
    VentanaPrincipal._vigente.close()
    ui.asentar()


# ============================================================ H13
def escenario_h13():
    """El recolector de basura de Python solo corre en el hilo de la interfaz (si corre en uno de fondo, puede
    destruir widgets de Qt desde ahi y cerrar el programa con un fallo nativo)."""
    import gc
    import threading
    import time
    import weakref

    ui._preparar_qt()
    from interfaz.app import recolectar_basura_solo_en_hilo_principal
    from PySide6.QtWidgets import QApplication

    principal = threading.get_ident()
    ejecuciones: list[int] = []
    gc.callbacks.append(lambda fase, info: ejecuciones.append(threading.get_ident()) if fase == "start" else None)
    temporizador = recolectar_basura_solo_en_hilo_principal(QApplication.instance())
    try:
        revisar(not gc.isenabled(), "el recolector automatico queda apagado")

        class Ciclo:
            def __init__(self):
                self.yo = self                       # una referencia a si mismo: solo el recolector lo libera

        def trabajo_de_fondo():
            for _ in range(300_000):
                Ciclo()                              # mucha basura ciclica: antes disparaba el recolector aqui

        hilo = threading.Thread(target=trabajo_de_fondo)
        hilo.start()
        hilo.join()
        revisar(not [i for i in ejecuciones if i != principal], f"un hilo de fondo con mucha basura no dispara el recolector ({len(ejecuciones)} ejecuciones)")

        objetivo = Ciclo()
        ref = weakref.ref(objetivo)
        del objetivo
        revisar(ref() is not None, "una basura ciclica no se libera sola de inmediato")
        revisar(ui.esperar(lambda: ref() is None, 5), "pero el temporizador del hilo principal la recoge en unos segundos")
        revisar(ejecuciones and set(ejecuciones) == {principal}, "y solo lo hace el hilo principal")
        time.sleep(0)
    finally:
        temporizador.stop()
        gc.callbacks.clear()
        gc.enable()


# ============================================================ H14
def escenario_h14():
    """El cierre fatal que se vio al cambiar de apariencia (basura de Python destruida desde un hilo de fondo)."""
    import subprocess

    guion = str(Path(__file__).with_name("_repro_recoleccion.py"))
    entorno = {**os.environ, "QT_QPA_PLATFORM": "offscreen"}
    entorno.pop("DM_APARIENCIA", None)
    sin = subprocess.run([sys.executable, guion, "sin"], env=entorno, capture_output=True, text=True, timeout=120, check=False)
    revisar(sin.returncode != 0, f"control: imitando el comportamiento de antes, el programa SI se cae (codigo {sin.returncode})")
    con = subprocess.run([sys.executable, guion, "con"], env=entorno, capture_output=True, text=True, timeout=120, check=False)
    revisar(con.returncode == 0, f"con el arreglo, dos cambios de apariencia y basura en hilos de fondo no lo tumban (codigo {con.returncode} {con.stderr.strip()[-100:]})")


# ============================================================ H15
def escenario_h15():
    """Al construir la ventana no aparece ninguna ventanita suelta (antes cada tabla parpadeaba como ventana propia)."""
    ui._preparar_qt()
    arrancar_base()
    from PySide6.QtCore import QEvent, QObject
    from PySide6.QtWidgets import QApplication, QWidget

    from interfaz.ventana_principal import VentanaPrincipal

    sueltas: list[str] = []

    class Espia(QObject):
        def eventFilter(self, obj, ev):  # noqa: N802
            if ev.type() == QEvent.Type.Show and isinstance(obj, QWidget) and obj.isWindow() and not isinstance(obj, VentanaPrincipal):
                sueltas.append(type(obj).__name__)
            return False

    espia = Espia()
    QApplication.instance().installEventFilter(espia)
    v = VentanaPrincipal()
    ui.asentar()
    revisar(not sueltas, f"construir la ventana no muestra ninguna ventana suelta ({len(sueltas)}: {sorted(set(sueltas))})")
    v.show()
    for pid in list(v._por_id):
        v.mostrar(pid)
        ui.asentar()
    revisar(not sueltas, f"ni al recorrer los {len(v._por_id)} apartados ({len(sueltas)}: {sorted(set(sueltas))})")
    QApplication.instance().removeEventFilter(espia)
    v.close()
    ui.asentar()


ESCENARIOS = {
    "h1": ("H1  Un dia completo manejando solo la interfaz", escenario_h1),
    "h2": ("H2  Datos incompletos o repetidos: avisa y no guarda", escenario_h2),
    "h3": ("H3  Borrar: protege lo que tiene historial", escenario_h3),
    "h4": ("H4  Avisos verdes consecutivos", escenario_h4),
    "h5": ("H5  Avisos simultaneos sin taparse", escenario_h5),
    "h6": ("H6  Vista previa de impresiones con datos de ejemplo", escenario_h6),
    "h7": ("H7  Nada que imprimir: aviso flotante", escenario_h7),
    "h8": ("H8  Cuadros de mensaje y linea de estado del pago", escenario_h8),
    "h9": ("H9  Apariencia clara y oscura: legibilidad y eleccion", escenario_h9),
    "h10": ("H10 Todos los apartados abren en cada apariencia", escenario_h10),
    "h11": ("H11 Baldosas de color en toda la aplicacion", escenario_h11),
    "h12": ("H12 Cambiar de apariencia en el momento", escenario_h12),
    "h13": ("H13 El recolector de basura solo corre en el hilo principal", escenario_h13),
    "h14": ("H14 Cambiar de apariencia no tumba el programa (regresion del fallo nativo)", escenario_h14),
    "h15": ("H15 Ninguna ventana suelta parpadea al construir la ventana", escenario_h15),
}

if __name__ == "__main__":
    arnes.ejecutar(__file__, ESCENARIOS, "FUNCIONAL - un dia de trabajo por la interfaz")
