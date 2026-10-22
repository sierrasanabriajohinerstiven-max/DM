"""Lo que se imprime: el total en letras y los datos de facturas y recibos.

    venv\\Scripts\\python tests\\documentos.py
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import _arnes as arnes
from _arnes import arrancar_base, casi, revisar


# ============================================================ L1
def escenario_l1():
    """El total en letras se escribe en español correcto."""
    from utils.numero_a_letras import pesos_en_letras

    esperado = {
        0: "Cero pesos m/cte.",
        1: "Un peso m/cte.",
        2: "Dos pesos m/cte.",
        15: "Quince pesos m/cte.",
        21: "Veintiún pesos m/cte.",
        30: "Treinta pesos m/cte.",
        31: "Treinta y un pesos m/cte.",
        100: "Cien pesos m/cte.",
        101: "Ciento un pesos m/cte.",
        999: "Novecientos noventa y nueve pesos m/cte.",
        1000: "Mil pesos m/cte.",
        1001: "Mil un pesos m/cte.",
        1021: "Mil veintiún pesos m/cte.",
        21000: "Veintiún mil pesos m/cte.",
        21001: "Veintiún mil un pesos m/cte.",
        61500: "Sesenta y un mil quinientos pesos m/cte.",
        28800: "Veintiocho mil ochocientos pesos m/cte.",
        100000: "Cien mil pesos m/cte.",
        101000: "Ciento un mil pesos m/cte.",
        1000000: "Un millón de pesos m/cte.",
        1000001: "Un millón un pesos m/cte.",
        1500000: "Un millón quinientos mil pesos m/cte.",
        2000000: "Dos millones de pesos m/cte.",
        21000000: "Veintiún millones de pesos m/cte.",
        1000000000: "Mil millones de pesos m/cte.",
        1000000000000: "Un billón de pesos m/cte.",
        2000000000000: "Dos billones de pesos m/cte.",
        1999.8: "Dos mil pesos m/cte.",
    }
    for monto, texto in esperado.items():
        try:
            obtenido = pesos_en_letras(monto)
        except Exception as e:  # noqa: BLE001
            obtenido = f"EXCEPCION {type(e).__name__}"
        revisar(obtenido == texto, f"{monto!r} -> «{obtenido}» (esperado «{texto}»)")


# ============================================================ L2
def escenario_l2():
    """Ningun monto permitido por la aplicacion rompe la factura, y el texto siempre es limpio."""
    from utils.numeros import LIMITE_DINERO
    from utils.numero_a_letras import pesos_en_letras

    muestras = list(range(0, 3001)) + [10 ** k + d for k in range(4, 15) for d in (-1, 0, 1)] \
        + [int(LIMITE_DINERO), int(LIMITE_DINERO) - 1, 999_999_999_999_999]
    fallos = []
    for n in muestras:
        try:
            t = pesos_en_letras(n)
        except Exception as e:  # noqa: BLE001
            fallos.append((n, type(e).__name__))
            continue
        if ("  " in t or not t[0].isupper() or not t.endswith(("pesos m/cte.", "peso m/cte.")) or " uno pesos" in t
                or " uno mil" in t or "unos" in t):
            fallos.append((n, t))
    revisar(not fallos, f"{len(muestras)} montos de 0 a 1e15 dan un texto limpio y sin excepcion ({fallos[:3]})")


# ============================================================ L3
def escenario_l3():
    """Datos de la factura con caracteres raros, textos largos y campos vacios."""
    arrancar_base()
    from controllers.cliente_controller import ClienteController
    from controllers.deuda_controller import DeudaController
    from controllers.producto_controller import ProductoController
    from controllers.recibo_controller import ReciboController
    from controllers.venta_controller import VentaController

    pc, cc = ProductoController(), ClienteController()
    raros = ['Gaseosa "Cola" <b>1.5L</b> & más', "Ñandú — café ☕ 100% (grande)", "x" * 300, "línea\ncon salto",
             "</script><img src=x onerror=alert(1)>"]
    ids = []
    for i, nombre in enumerate(raros):
        r = pc.crear(f"P{i}", nombre, 1000 + i, 100, "unidad", 1, None, None, [])
        revisar(r.get("ok"), f"se crea el producto con nombre raro #{i} ({r.get('error', '')})")
        ids.append(r["id"])
    cli = cc.crear({"nombre": 'Doña "Ñ" <Perez> & Hijos', "telefono": "3001234567"})["id"]
    sin_datos = cc.crear({"nombre": "Solo nombre", "telefono": "1"})["id"]

    vc = VentaController()
    items = [{"producto_id": p, "cantidad": 2, "precio_unitario": 1000, "factor_presentacion": 1} for p in ids]
    v = vc.crear_venta_directa(cli, 1000, 0, items)
    revisar(v.get("ok"), f"la venta con nombres raros se registra ({v.get('error', '')})")
    datos = vc.datos_factura(v["venta_id"])
    revisar(datos.get("ok"), "los datos de la factura se arman")
    try:
        texto = json.dumps(datos, ensure_ascii=False)
        revisar(json.loads(texto)["items"][0]["nombre"] == raros[0], "van a la plantilla como JSON valido y sin perder caracteres")
    except (TypeError, ValueError) as e:
        revisar(False, f"los datos de la factura son serializables a JSON ({e})")
    revisar(casi(datos["total"], 10000, 0.01) and "Diez mil" in datos["total_letras"], "el total y el total en letras coinciden")

    # cliente con casi todo vacio
    v2 = vc.crear_venta_directa(sin_datos, 1000, 0, items[:1])
    d2 = vc.datos_factura(v2["venta_id"])
    revisar(d2.get("ok") and d2["cliente"]["documento"] == "" and d2["cliente"]["direccion"] == "",
            "un cliente sin documento ni direccion da campos vacios, no errores")

    # factura con muchas lineas (paginacion de la plantilla)
    muchos = []
    for i in range(60):
        r = pc.crear(f"M{i:03d}", f"Producto de relleno {i}", 500, 100, "unidad", 1, None, None, [])
        muchos.append({"producto_id": r["id"], "cantidad": 1, "precio_unitario": 500, "factor_presentacion": 1})
    v3 = vc.crear_venta_directa(cli, 30000, 0, muchos)
    d3 = vc.datos_factura(v3["venta_id"])
    revisar(v3.get("ok") and len(d3["items"]) == 60 and casi(d3["total"], 30000), "una venta de 60 lineas se arma completa")

    # recibo de abono sobre esa venta con datos raros
    DeudaController()
    rc = ReciboController()
    revisar(rc.datos_impresion(v["consecutivo"]).get("ok"), "se puede pedir la impresion por numero de recibo")
    revisar(rc.datos_impresion(999999).get("ok") is False, "un numero de recibo que no existe da un mensaje, no una excepcion")
    revisar(vc.datos_factura(999999).get("ok") is False, "una venta que no existe da un mensaje, no una excepcion")


LOG_MOTOR: list[str] = []


def _diag() -> str:
    """Lo que el motor de facturas dejo en el registro: si algo falla en un equipo ajeno (el
    CI), este texto dice POR QUE sin tener que adivinar."""
    return " | ".join(LOG_MOTOR[-4:]) or "sin mensajes del motor"


def _motor_y_app():
    """QApplication offscreen + el motor de facturas (QtWebEngine oculto)."""
    import logging

    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    import interfaz.app  # noqa: F401  (fija las banderas de QtWebEngine antes de crear la app)
    from PySide6.QtWidgets import QApplication

    from interfaz.dialogos.mensaje import Mensaje

    class _Anota(logging.Handler):
        def emit(self, registro):
            LOG_MOTOR.append(f"{registro.levelname}: {registro.getMessage()[:150]}")

    logging.getLogger("dm.impresion").addHandler(_Anota())
    logging.getLogger("dm.impresion").setLevel(logging.INFO)
    # Un cuadro de mensaje modal en una prueba bloquea para siempre (nadie lo cierra): se anota y sigue.
    Mensaje.warning = staticmethod(lambda *a, **k: LOG_MOTOR.append("AVISO al usuario: " + " ".join(str(x) for x in a[1:3])))

    app = QApplication.instance() or QApplication(sys.argv)
    from facturas.impresora import MotorFacturas

    return app, MotorFacturas()


def _generar_pdf(app, motor, datos, ruta, segundos=60):
    """Pide el PDF y espera. Devuelve ('ok', ruta) o ('fallo', mensaje) o ('nada', None)."""
    import time

    res = {}
    motor.exportar_pdf(datos, ruta, al_terminar=lambda r: res.update(ok=r), al_fallar=lambda m: res.update(fallo=m))
    limite = time.time() + segundos
    while time.time() < limite and not res:
        app.processEvents()
        time.sleep(0.02)
    if "ok" in res:
        return "ok", res["ok"]
    if "fallo" in res:
        return "fallo", res["fallo"]
    return "nada", None


def _texto_pdf(ruta) -> tuple[int, str]:
    """(paginas, texto de todas) del PDF, leido con QtPdf."""
    from PySide6.QtPdf import QPdfDocument

    doc = QPdfDocument()
    doc.load(str(ruta))
    paginas = doc.pageCount()
    return paginas, "\n".join(doc.getAllText(i).text() for i in range(paginas))


# ============================================================ L4
def escenario_l4():
    """El PDF de la factura y del recibo de abono se genera de verdad y dice lo que debe."""
    arrancar_base()
    from controllers.cliente_controller import ClienteController
    from controllers.deuda_controller import DeudaController
    from controllers.producto_controller import ProductoController
    from controllers.recibo_controller import ReciboController
    from controllers.venta_controller import VentaController

    pc = ProductoController()
    pc.crear("A", "Arroz <b>Diana</b> 500g", 3800, 1000, "unidad", 1, None, None, [])
    pid = pc.listar_dict()[0]["id"]
    cli = ClienteController().crear({"nombre": 'Doña "Ñ" Pérez & Hijos', "telefono": "3001234567"})["id"]
    vc = VentaController()
    v = vc.crear_venta_directa(cli, 3000, 0, [{"producto_id": pid, "cantidad": 2, "precio_unitario": 3800, "factor_presentacion": 1}])

    app, motor = _motor_y_app()
    carpeta = Path(os.environ["DM_DATA_DIR"])
    estado, ruta = _generar_pdf(app, motor, vc.datos_factura(v["venta_id"]), carpeta / "factura.pdf")
    revisar(estado == "ok", f"se genera el PDF de la factura ({estado}: {ruta}) [{_diag()}]")
    if estado != "ok":
        return                      # sin PDF no hay nada mas que comprobar (y ruta seria el mensaje de error)
    contenido = Path(ruta).read_bytes()
    revisar(contenido.startswith(b"%PDF-") and b"%%EOF" in contenido[-64:] and len(contenido) > 20000,
            f"es un PDF completo ({len(contenido)} bytes)")
    paginas, texto = _texto_pdf(ruta)
    revisar(paginas == 1, f"una hoja ({paginas})")
    for esperado in ("FACTURA DE VENTA", "0001", 'Doña "Ñ" Pérez & Hijos', "3001234567", "3.800", "7.600",
                     "Cuatro mil seiscientos pesos m/cte." if False else "Siete mil seiscientos pesos m/cte.", "Crédito"):
        revisar(esperado in texto, f"el papel dice «{esperado}»")
    revisar("<b>Diana</b>" in texto, "el nombre con etiquetas HTML sale como texto literal (no se interpreta)")

    # recibo de abono
    DeudaController().registrar_abono_general(cli, 1000)
    abono = ReciboController().datos_abono_cliente(1)
    estado, ruta = _generar_pdf(app, motor, abono, carpeta / "abono.pdf")
    paginas, texto = _texto_pdf(ruta)
    revisar(estado == "ok" and paginas == 1 and "RECIBO DE ABONO" in texto and "1.000" in texto and "Mil pesos m/cte." in texto,
            f"el recibo de abono dice RECIBO DE ABONO, 1.000 y «Mil pesos m/cte.» ({estado}, {paginas} hoja)")

    # paginacion: hasta 24 lineas caben en una hoja; despues, 20 por hoja
    for n, hojas in ((24, 1), (25, 2), (60, 3)):
        items = []
        for i in range(n):
            r = pc.crear(f"Z{n}_{i:02d}", f"Producto relleno {n}-{i:02d}", 100, 100, "unidad", 1, None, None, [])
            items.append({"producto_id": r["id"], "cantidad": 1, "precio_unitario": 100, "factor_presentacion": 1})
        venta = vc.crear_venta_directa(cli, n * 100, 0, items)
        estado, ruta = _generar_pdf(app, motor, vc.datos_factura(venta["venta_id"]), carpeta / f"f{n}.pdf")
        paginas, texto = _texto_pdf(ruta)
        faltan = [i for i in range(n) if f"Producto relleno {n}-{i:02d}" not in texto]
        revisar(estado == "ok" and paginas == hojas and not faltan,
                f"factura de {n} lineas: {hojas} hoja(s) y no se pierde ninguna linea ({paginas} hojas, faltan {faltan[:3]})")


# ============================================================ L5
def escenario_l5():
    """Si falta la plantilla de la factura, se avisa del error (antes: silencio total)."""
    arrancar_base()
    from controllers.cliente_controller import ClienteController
    from controllers.producto_controller import ProductoController
    from controllers.venta_controller import VentaController

    pc = ProductoController()
    pc.crear("A", "Arroz", 3800, 100, "unidad", 1, None, None, [])
    cli = ClienteController().crear({"nombre": "Ana", "telefono": "300"})["id"]
    vc = VentaController()
    v = vc.crear_venta_directa(cli, 3800, 0, [{"producto_id": pc.listar_dict()[0]["id"], "cantidad": 1, "precio_unitario": 3800, "factor_presentacion": 1}])

    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    import interfaz.app  # noqa: F401
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication(sys.argv)
    import facturas.impresora as impresora

    impresora.PLANTILLA = Path(os.environ["DM_DATA_DIR"]) / "no_existe.html"      # la plantilla "desaparece"
    motor = impresora.MotorFacturas()
    datos = vc.datos_factura(v["venta_id"])
    for intento in (1, 2):
        estado, detalle = _generar_pdf(app, motor, datos, Path(os.environ["DM_DATA_DIR"]) / f"x{intento}.pdf", segundos=12)
        revisar(estado == "fallo" and "PDF" in (detalle or ""),
                f"intento {intento}: sin plantilla se avisa con un mensaje ({estado}: {detalle})")
    revisar(not (Path(os.environ["DM_DATA_DIR"]) / "x1.pdf").exists(), "y no se deja un PDF vacio")


# ============================================================ L6
def escenario_l6():
    """Varios PDF pedidos casi a la vez: cada uno sale con SUS datos, en orden, y uno malo no frena a los demas."""
    arrancar_base()
    import time

    from controllers.cliente_controller import ClienteController
    from controllers.producto_controller import ProductoController
    from controllers.venta_controller import VentaController

    pc, cc, vc = ProductoController(), ClienteController(), VentaController()
    pc.crear("A", "Arroz", 3800, 1000, "unidad", 1, None, None, [])
    pid = pc.listar_dict()[0]["id"]
    nombres = ["Cliente AAA", "Cliente BBB", "Cliente CCC", "Cliente DDD", "Cliente EEE"]
    datos = []
    for i, nombre in enumerate(nombres):
        cli = cc.crear({"nombre": nombre, "telefono": f"30{i}"})["id"]
        v = vc.crear_venta_directa(cli, 3800 * (i + 1), 0, [{"producto_id": pid, "cantidad": i + 1, "precio_unitario": 3800, "factor_presentacion": 1}])
        datos.append(vc.datos_factura(v["venta_id"]))

    app, motor = _motor_y_app()
    carpeta = Path(os.environ["DM_DATA_DIR"])
    resultados = {}
    orden = []

    def pedir(clave, d, ruta):
        motor.exportar_pdf(d, str(ruta), al_terminar=lambda r: (resultados.__setitem__(clave, ("ok", r)), orden.append(clave)),
                           al_fallar=lambda m: (resultados.__setitem__(clave, ("fallo", m)), orden.append(clave)))

    # 5 pedidos SIN esperar, y uno malo (carpeta que no existe) en medio
    for i, d in enumerate(datos[:2]):
        pedir(i, d, carpeta / f"f{i}.pdf")
    pedir("malo", datos[2], carpeta / "no_existe" / "x.pdf")
    for i, d in enumerate(datos[3:], start=3):
        pedir(i, d, carpeta / f"f{i}.pdf")

    limite = time.time() + 90
    while time.time() < limite and len(resultados) < 5:
        app.processEvents()
        time.sleep(0.02)
    revisar(len(resultados) == 5, f"los 5 pedidos terminan, con exito o con error ({len(resultados)})")
    revisar(orden == [0, 1, "malo", 3, 4], f"y en el mismo orden en que se pidieron ({orden})")
    revisar(resultados.get("malo", ("", ""))[0] == "fallo", "el que no se puede guardar avisa de su error")
    for i, nombre in enumerate(nombres):
        if i == 2:
            continue
        estado = resultados.get(i, ("nada", ""))[0]
        revisar(estado == "ok", f"{nombre}: se genero el PDF ({estado})")
        if estado == "ok":
            _paginas, texto = _texto_pdf(carpeta / f"f{i}.pdf")
            otros = [n for n in nombres if n != nombre and n in texto]
            revisar(nombre in texto and not otros, f"{nombre}: el PDF tiene sus datos y los de nadie mas (mezclo con {otros})")


# ============================================================ L7
def escenario_l7():
    """Si QtWebEngine nunca responde, el trabajo se da por fallido y la cola sigue."""
    arrancar_base()

    from controllers.cliente_controller import ClienteController
    from controllers.producto_controller import ProductoController
    from controllers.venta_controller import VentaController

    pc = ProductoController()
    pc.crear("A", "Arroz", 3800, 100, "unidad", 1, None, None, [])
    cli = ClienteController().crear({"nombre": "Ana", "telefono": "300"})["id"]
    vc = VentaController()
    v = vc.crear_venta_directa(cli, 3800, 0, [{"producto_id": pc.listar_dict()[0]["id"], "cantidad": 1, "precio_unitario": 3800, "factor_presentacion": 1}])
    datos = vc.datos_factura(v["venta_id"])

    import facturas.impresora as impresora

    impresora.TIEMPO_MAXIMO_TRABAJO_MS = 1500          # en uso real son 60 s
    app, motor = _motor_y_app()
    carpeta = Path(os.environ["DM_DATA_DIR"])

    pagina = motor._vista.page()
    real = pagina.printToPdf
    pagina.printToPdf = lambda *a, **k: None            # QtWebEngine "se cuelga": nunca llama de vuelta
    estado1, detalle1 = _generar_pdf(app, motor, datos, carpeta / "colgado.pdf", segundos=20)
    revisar(estado1 == "fallo", f"el trabajo colgado se da por fallido a los pocos segundos ({estado1})")
    pagina.printToPdf = real
    estado2, _ = _generar_pdf(app, motor, datos, carpeta / "despues.pdf", segundos=60)
    revisar(estado2 == "ok", f"y el siguiente trabajo funciona con normalidad ({estado2})")


# ============================================================ L8
def escenario_l8():
    """Imprimir en 'papel' (aqui un PDF por la misma ruta que una impresora): antes lanzaba un error."""
    arrancar_base()
    import time

    from controllers.cliente_controller import ClienteController
    from controllers.producto_controller import ProductoController
    from controllers.venta_controller import VentaController

    pc = ProductoController()
    pc.crear("A", "Arroz", 3800, 100, "unidad", 1, None, None, [])
    cli = ClienteController().crear({"nombre": "Cliente Impreso", "telefono": "300"})["id"]
    vc = VentaController()
    v = vc.crear_venta_directa(cli, 7600, 0, [{"producto_id": pc.listar_dict()[0]["id"], "cantidad": 2, "precio_unitario": 3800, "factor_presentacion": 1}])
    datos = vc.datos_factura(v["venta_id"])

    app, motor = _motor_y_app()
    from PySide6.QtGui import QPageSize
    from PySide6.QtPrintSupport import QPrinter

    carpeta = Path(os.environ["DM_DATA_DIR"])
    salida = carpeta / "impresa.pdf"
    printer = QPrinter(QPrinter.PrinterMode.HighResolution)
    printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
    printer.setOutputFileName(str(salida))
    printer.setPageSize(QPageSize(QPageSize.PageSizeId.Letter))

    errores = []
    resultado = {}
    import sys as _sys
    _sys.excepthook = lambda tipo, valor, rastro: errores.append(f"{tipo.__name__}: {valor}")
    motor.imprimir_en(printer, datos, al_terminar=lambda ok: resultado.update(ok=ok))
    limite = time.time() + 60
    while time.time() < limite and not resultado:
        app.processEvents()
        time.sleep(0.02)
    revisar(not errores, f"imprimir no lanza ninguna excepcion ({errores[:1]})")
    revisar(resultado.get("ok") is True, f"la impresion termina bien ({resultado})")
    revisar(salida.exists() and salida.read_bytes().startswith(b"%PDF-"), "y sale un documento")
    if salida.exists():
        # Lo que sale por la via de impresora es una imagen (sin capa de texto): se juzga por
        # la pagina renderizada. Una hoja en blanco o a medias no pasaria.
        from PySide6.QtCore import QSize
        from PySide6.QtPdf import QPdfDocument

        doc = QPdfDocument()
        doc.load(str(salida))
        imagen = doc.render(0, QSize(850, 1100)).scaled(85, 110)
        pixeles = [imagen.pixelColor(x, y) for x in range(imagen.width()) for y in range(imagen.height())]
        no_blancos = sum(1 for c in pixeles if (c.red(), c.green(), c.blue()) != (255, 255, 255)) / len(pixeles)
        rojos = sum(1 for c in pixeles if c.red() > 170 and c.green() < 90 and c.blue() < 90)    # el numero de factura
        azules = sum(1 for c in pixeles if c.blue() > 180 and c.red() < 90)                     # cabecera, tabla y total
        revisar(doc.pageCount() == 1 and no_blancos > 0.08 and rojos >= 3 and azules >= 150,
                f"la hoja impresa tiene el contenido de la factura (1 hoja, {no_blancos:.0%} con tinta, {rojos} px del numero, {azules} px azules)")

    # un PDF y una impresion pedidos seguidos no se pisan
    resultado2, pdf = {}, {}
    otro = QPrinter(QPrinter.PrinterMode.HighResolution)
    otro.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
    otro.setOutputFileName(str(carpeta / "impresa2.pdf"))
    otro.setPageSize(QPageSize(QPageSize.PageSizeId.Letter))
    motor.exportar_pdf(datos, str(carpeta / "pdf.pdf"), al_terminar=lambda r: pdf.update(ok=r), al_fallar=lambda m: pdf.update(fallo=m))
    motor.imprimir_en(otro, datos, al_terminar=lambda ok: resultado2.update(ok=ok))
    limite = time.time() + 60
    while time.time() < limite and not (pdf and resultado2):
        app.processEvents()
        time.sleep(0.02)
    revisar("ok" in pdf and resultado2.get("ok") is True, f"un PDF y una impresion pedidos seguidos terminan los dos bien ({pdf}, {resultado2})")


# ============================================================ L9
def escenario_l9():
    """Los listados imprimibles (clientes, inventario, cartera...): todas las filas, paginados, y la vista previa abre."""
    # Plataforma real de Windows (no se muestra ninguna ventana): `offscreen` no trae las fuentes del
    # sistema y todo el texto saldria como cuadros.
    os.environ["QT_QPA_PLATFORM"] = "windows"
    import interfaz.app  # noqa: F401
    from PySide6.QtPdf import QPdfDocument
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication(sys.argv)
    from interfaz import tema
    from interfaz.impresion import Reporte, VistaPreviaPdf
    from utils import temporales

    tema.aplicar(app)
    filas = [[f"C{i:04d}", f'Cliente <{i}> & "Ñ" \u202e', f"{i * 1000:,}".replace(",", ".")] for i in range(300)]
    rep = Reporte("Clientes", ["Código", "Nombre", "Valor"], filas, etiqueta_tipo="CLIENTES",
                  resumen="300 en total", columnas_numero={2}, caja_totales=[("Total", "$ 1")])
    ruta = rep.a_pdf_temporal()
    revisar(Path(ruta).parent == temporales.carpeta(), "el PDF del listado va a la carpeta temporal privada")
    doc = QPdfDocument()
    doc.load(ruta)
    paginas = doc.pageCount()
    texto = "\n".join(doc.getAllText(i).text() for i in range(paginas))
    faltan = [i for i in range(300) if f"C{i:04d}" not in texto]
    revisar(paginas > 1 and not faltan, f"300 filas: {paginas} paginas y no falta ninguna ({faltan[:3]})")
    revisar("<5>" in texto and "Página 1 de" in texto and "CLIENTES" in texto and "300 en total" in texto,
            "se ve el titulo, el resumen, los caracteres especiales como texto y la numeracion de paginas")
    revisar(texto.count("Código") >= paginas, "el encabezado de la tabla se repite en cada pagina")

    v = VistaPreviaPdf(ruta, "Prueba")
    revisar(any(type(h).__name__ == "QPdfView" for h in v.findChildren(object)), "la vista previa muestra el PDF en pantalla")
    # Un PDF que no existe no debe tumbar la ventana: si construirla lanzara una excepcion, este
    # escenario fallaria (no se afirma nada mas porque el visor vacio no tiene nada que comprobar).
    VistaPreviaPdf(str(Path(os.environ["DM_DATA_DIR"]) / "no_existe.pdf"), "Prueba2")

    vacio = Reporte("Vacio", ["A", "B"], [], etiqueta_tipo="VACIO")
    doc2 = QPdfDocument()
    doc2.load(vacio.a_pdf_temporal())
    revisar(doc2.pageCount() == 1, "un listado sin filas da una hoja con solo el encabezado")
    temporales.limpiar()


# ============================================================ L10
def escenario_l10():
    """Una carga de la plantilla que falla de forma pasajera se reintenta; una que falla siempre se informa; y si
    el proceso de render muere, el motor se recupera (antes quedaba inutilizado hasta reiniciar)."""
    arrancar_base()
    import time

    from controllers.cliente_controller import ClienteController
    from controllers.producto_controller import ProductoController
    from controllers.venta_controller import VentaController

    pc = ProductoController()
    pc.crear("A", "Arroz", 3800, 100, "unidad", 1, None, None, [])
    cli = ClienteController().crear({"nombre": "Ana", "telefono": "300"})["id"]
    vc = VentaController()
    v = vc.crear_venta_directa(cli, 3800, 0, [{"producto_id": pc.listar_dict()[0]["id"], "cantidad": 1, "precio_unitario": 3800, "factor_presentacion": 1}])
    datos = vc.datos_factura(v["venta_id"])
    carpeta = Path(os.environ["DM_DATA_DIR"])

    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    import interfaz.app  # noqa: F401
    from PySide6.QtCore import QUrl

    import facturas.impresora as impresora

    real = impresora.MotorFacturas._cargar
    cuenta = {"n": 0}

    def falla_la_primera(self):
        cuenta["n"] += 1
        if cuenta["n"] == 1:
            self._vista.load(QUrl("http://127.0.0.1:9/"))      # nadie escucha: la carga falla
        else:
            real(self)

    impresora.PAUSA_REINTENTO_MS = 100
    impresora.MotorFacturas._cargar = falla_la_primera
    app, motor = _motor_y_app()
    estado, detalle = _generar_pdf(app, motor, datos, carpeta / "reintento.pdf", segundos=60)
    revisar(estado == "ok" and cuenta["n"] == 2,
            f"si la primera carga falla, se reintenta y el PDF sale ({estado}, {cuenta['n']} cargas) [{_diag()}]")

    # --- el proceso de render muere con un trabajo en marcha
    resultado = {}
    motor.exportar_pdf(datos, str(carpeta / "en_marcha.pdf"), al_terminar=lambda r: resultado.update(ok=r),
                       al_fallar=lambda m: resultado.update(fallo=m))
    motor._al_morir_render(None, 9)                           # simula que Chromium se cayo
    revisar("fallo" in resultado, "el trabajo que estaba en marcha se da por fallido")
    estado, _ = _generar_pdf(app, motor, datos, carpeta / "tras_la_caida.pdf", segundos=60)
    revisar(estado == "ok", f"y despues de la caida el motor recarga la plantilla y vuelve a funcionar ({estado}) [{_diag()}]")

    # --- una carga que falla SIEMPRE: se informa tras los reintentos, sin colgarse
    cuenta["n"] = 0
    impresora.MotorFacturas._cargar = lambda self: (cuenta.__setitem__("n", cuenta["n"] + 1),
                                                    self._vista.load(QUrl("http://127.0.0.1:9/")))
    motor2 = impresora.MotorFacturas()
    t0 = time.time()
    estado, _ = _generar_pdf(app, motor2, datos, carpeta / "siempre_falla.pdf", segundos=30)
    revisar(estado == "fallo" and cuenta["n"] == impresora.MAX_REINTENTOS_CARGA + 1 and time.time() - t0 < 25,
            f"si siempre falla se informa tras {impresora.MAX_REINTENTOS_CARGA + 1} intentos, sin colgarse ({estado}, {cuenta['n']} cargas)")
    impresora.MotorFacturas._cargar = real


ESCENARIOS = {
    "l1": ("L1  Total en letras", escenario_l1),
    "l2": ("L2  Total en letras en todo el rango permitido", escenario_l2),
    "l3": ("L3  Datos de factura con caracteres raros", escenario_l3),
    "l4": ("L4  El PDF de la factura y del abono se genera y dice lo correcto", escenario_l4),
    "l5": ("L5  Plantilla de factura ausente", escenario_l5),
    "l6": ("L6  Varios PDF a la vez: cada uno con sus datos y en orden", escenario_l6),
    "l7": ("L7  QtWebEngine que no responde", escenario_l7),
    "l8": ("L8  Imprimir en papel (a PDF) por la ruta de una impresora", escenario_l8),
    "l9": ("L9  Listados imprimibles y vista previa", escenario_l9),
    "l10": ("L10 Plantilla que no carga: reintento, recuperacion y aviso", escenario_l10),
}

if __name__ == "__main__":
    arnes.ejecutar(__file__, ESCENARIOS, "DOCUMENTOS - texto y datos de lo que se imprime")
