"""Impresión y vista previa de los documentos sencillos de la app.

Las FACTURAS y los RECIBOS van por su propio motor (`facturas/impresora.py`,
un WebView oculto con una plantilla al milímetro). Aquí van los papeles simples
—un pedido, la lista de bajo stock, un estado de cuenta— que son solo un título
y una lista: para eso basta `QTextDocument`, sin arrastrar QtWebEngine.

Todo sale en hoja CARTA. La vista previa (`QPrintPreviewDialog`) trae zoom,
paso de páginas y el botón de imprimir; para guardar en PDF se elige
"Microsoft Print to PDF" como impresora, o el botón "Guardar PDF".
"""

from __future__ import annotations

import shutil
from datetime import date
from html import escape
from pathlib import Path


def _pesos(v) -> str:
    return "$" + f"{round(float(v or 0)):,}".replace(",", ".")

from PySide6.QtCore import QMarginsF, Qt
from PySide6.QtGui import QPageLayout, QPageSize, QTextDocument
from PySide6.QtPrintSupport import QPrinter, QPrintPreviewDialog
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from config import EMPRESA

_ESTILO = """
  body { font-family: Arial, sans-serif; color: #1b1b1b; font-size: 11pt; }
  h1 { font-size: 17pt; margin: 0 0 2px; }
  .marca { color: #1F4E9C; font-weight: bold; }
  .sub { color: #555; font-size: 10pt; margin: 0 0 14px; }
  table { border-collapse: collapse; width: 100%; margin-top: 8px; }
  th, td { border: 1px solid #bbb; padding: 6px 8px; text-align: left; font-size: 10.5pt; }
  th { background: #eef3fb; }
  td.num { text-align: right; }
  .lista { white-space: pre-wrap; font-size: 12pt; line-height: 1.6; margin-top: 6px; }
  .pie { margin-top: 26px; color: #777; font-size: 9pt; }
  .firma { margin-top: 40px; border-top: 1px solid #333; width: 55%; padding-top: 4px; font-size: 10pt; }
"""


def _printer_carta() -> QPrinter:
    printer = QPrinter(QPrinter.PrinterMode.HighResolution)
    printer.setPageSize(QPageSize(QPageSize.PageSizeId.Letter))
    printer.setPageMargins(QMarginsF(14, 14, 14, 16), QPageLayout.Unit.Millimeter)
    return printer


def _pagina(titulo: str, cuerpo: str) -> str:
    empresa = escape(EMPRESA.get("nombre", "DM"))
    hoy = date.today().strftime("%d/%m/%Y")
    return f"""<html><head><style>{_ESTILO}</style></head><body>
      <h1><span class="marca">{empresa}</span> · {escape(titulo)}</h1>
      <p class="sub">Impreso el {hoy}</p>
      {cuerpo}
    </body></html>"""


def _documento(html: str) -> QTextDocument:
    doc = QTextDocument()
    doc.setHtml(html)
    return doc


def previsualizar(parent, titulo_ventana: str, html: str,
                  nombre_pdf: str = "documento") -> None:
    """Abre la vista previa. Añade un botón «Guardar PDF» a la barra."""
    doc = _documento(html)
    printer = _printer_carta()
    dlg = QPrintPreviewDialog(printer, parent)
    dlg.setWindowTitle(titulo_ventana)
    dlg.resize(920, 780)
    dlg.paintRequested.connect(doc.print_)
    _agregar_boton_pdf(dlg, doc, nombre_pdf)
    dlg.exec()


def _agregar_boton_pdf(dlg: QPrintPreviewDialog, doc: QTextDocument,
                       nombre_pdf: str) -> None:
    from PySide6.QtWidgets import QToolBar

    barra = dlg.findChild(QToolBar)
    if barra is None:
        return

    def guardar() -> None:
        ruta, _ = QFileDialog.getSaveFileName(
            dlg, "Guardar PDF", f"{nombre_pdf}.pdf", "PDF (*.pdf)")
        if not ruta:
            return
        if not ruta.lower().endswith(".pdf"):
            ruta += ".pdf"
        pr = _printer_carta()
        pr.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
        pr.setOutputFileName(ruta)
        doc.print_(pr)
        QMessageBox.information(dlg, "PDF", f"Guardado en:\n{ruta}")

    barra.addSeparator()
    accion = barra.addAction("Guardar PDF")
    accion.triggered.connect(guardar)


class VistaPreviaPdf(QDialog):
    """Muestra un PDF ya generado (una factura, un recibo) con botones para
    imprimirlo o guardarlo. Así el usuario lo VE antes de gastar papel."""

    def __init__(self, ruta_pdf: str, titulo: str = "Vista previa",
                 al_imprimir=None, parent=None):
        super().__init__(parent)
        self._ruta = str(ruta_pdf)
        self._al_imprimir = al_imprimir
        self.setWindowTitle(titulo)
        self.resize(760, 900)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        try:
            from PySide6.QtPdf import QPdfDocument
            from PySide6.QtPdfWidgets import QPdfView

            self._doc = QPdfDocument(self)
            self._doc.load(self._ruta)
            vista = QPdfView(self)
            vista.setPageMode(QPdfView.PageMode.MultiPage)
            vista.setZoomMode(QPdfView.ZoomMode.FitInView)
            vista.setDocument(self._doc)
            lay.addWidget(vista, 1)
        except Exception:  # noqa: BLE001 — sin visor, al menos deja guardar/imprimir
            from PySide6.QtWidgets import QLabel
            aviso = QLabel("No se pudo mostrar la vista previa en pantalla, pero "
                           "el documento sí se puede imprimir o guardar.")
            aviso.setWordWrap(True)
            aviso.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lay.addWidget(aviso, 1)

        pie = QHBoxLayout()
        pie.setContentsMargins(14, 10, 14, 12)
        pie.addStretch(1)
        b_guardar = QPushButton("Guardar PDF")
        b_guardar.clicked.connect(self._guardar)
        pie.addWidget(b_guardar)
        b_imprimir = QPushButton("  Imprimir")
        b_imprimir.setObjectName("primario")
        b_imprimir.clicked.connect(self._imprimir)
        pie.addWidget(b_imprimir)
        b_cerrar = QPushButton("Cerrar")
        b_cerrar.clicked.connect(self.reject)
        pie.addWidget(b_cerrar)
        lay.addLayout(pie)

    def _guardar(self) -> None:
        sugerido = Path(self._ruta).name
        ruta, _ = QFileDialog.getSaveFileName(self, "Guardar PDF", sugerido, "PDF (*.pdf)")
        if not ruta:
            return
        if not ruta.lower().endswith(".pdf"):
            ruta += ".pdf"
        try:
            shutil.copyfile(self._ruta, ruta)
            QMessageBox.information(self, "Guardado", f"Guardado en:\n{ruta}")
        except OSError as e:
            QMessageBox.warning(self, "No se pudo guardar", str(e))

    def _imprimir(self) -> None:
        if self._al_imprimir is not None:
            self._al_imprimir()
            self.accept()
            return
        QMessageBox.information(
            self, "Imprimir",
            "Para imprimir, guarda el PDF y ábrelo con el visor de Windows "
            "(ahí está el botón de la impresora).")


# ----------------------------------------------------------------- documentos


def previsualizar_pedido(parent, pedido: dict) -> None:
    quien = escape(pedido["para_quien"])
    tipo = escape(pedido["tipo_etiqueta"])
    fecha = pedido.get("fecha_limite_texto")
    lineas = escape(pedido["detalle"])
    nota = escape(pedido.get("notas") or "")

    cuerpo = f"""
      <table>
        <tr><th style="width:32%">{tipo}</th><td>{quien}</td></tr>
        {f'<tr><th>Para el</th><td>{escape(fecha)}</td></tr>' if fecha else ''}
      </table>
      <p style="margin-top:16px;font-weight:bold;">Pedido:</p>
      <div class="lista">{lineas}</div>
      {f'<p class="pie">Nota: {nota}</p>' if nota else ''}
      <div class="firma">Recibido / Entregado</div>
    """
    previsualizar(parent, f"Pedido · {pedido['para_quien']}",
                  _pagina("Pedido", cuerpo), f"Pedido_{pedido['para_quien']}")


def previsualizar_bajo_stock(parent, productos: list[dict]) -> None:
    if not productos:
        QMessageBox.information(parent, "Bajo stock",
                               "Ningún producto está por debajo del mínimo ahora mismo.")
        return
    filas = "".join(
        f"<tr><td>{escape(str(p.get('codigo', '')))}</td>"
        f"<td>{escape(p['nombre'])}</td>"
        f"<td class='num'>{p.get('stock_actual', p.get('stock', 0)):g}</td>"
        f"<td class='num'>{p.get('stock_minimo', p.get('minimo', 0)):g}</td></tr>"
        for p in productos
    )
    cuerpo = f"""
      <p>{len(productos)} producto(s) por debajo del mínimo. Sirve para armar el
         pedido al proveedor.</p>
      <table>
        <tr><th>Código</th><th>Producto</th><th class="num">Quedan</th>
            <th class="num">Mínimo</th></tr>
        {filas}
      </table>
    """
    previsualizar(parent, "Productos por acabarse",
                  _pagina("Productos por acabarse", cuerpo), "Bajo_stock")


def previsualizar_deudores(parent, deudores: list[dict]) -> None:
    """La lista de quién debe cuánto, para revisar o pasar cobrando."""
    if not deudores:
        QMessageBox.information(parent, "Fiado", "Nadie te debe nada ahora mismo.")
        return
    total = sum(d.get("monto", 0) for d in deudores)
    filas = "".join(
        f"<tr><td>{escape(d['nombre'])}</td>"
        f"<td>{escape(d.get('telefono') or '')}</td>"
        f"<td class='num'>{d.get('dias_atraso', 0):g}</td>"
        f"<td class='num'>{_pesos(d.get('monto'))}</td></tr>"
        for d in deudores
    )
    cuerpo = f"""
      <p>{len(deudores)} cliente(s) deben en total <b>{_pesos(total)}</b>.</p>
      <table>
        <tr><th>Cliente</th><th>Teléfono</th><th class="num">Días sin pagar</th>
            <th class="num">Debe</th></tr>
        {filas}
        <tr><th colspan="3" style="text-align:right">TOTAL</th>
            <th class="num">{_pesos(total)}</th></tr>
      </table>
    """
    previsualizar(parent, "Quién te debe", _pagina("Fiado — quién te debe", cuerpo),
                  "Fiado_quien_debe")


def previsualizar_facturas(parent, recibos: list[dict], desde: str, hasta: str) -> None:
    """El libro de recibos del rango que está a la vista."""
    if not recibos:
        QMessageBox.information(parent, "Facturas", "No hay recibos en ese rango.")
        return
    facturado = sum(r.get("total", 0) for r in recibos)
    sin_cobrar = sum(r.get("pendiente", 0) or 0 for r in recibos)
    filas = "".join(
        f"<tr><td>{escape(str(r.get('numero', '')))}</td>"
        f"<td>{escape(r.get('fecha', ''))}</td>"
        f"<td>{escape(r.get('tipo_etiqueta', ''))}</td>"
        f"<td>{escape(r.get('contraparte', ''))}</td>"
        f"<td class='num'>{_pesos(r.get('total'))}</td>"
        f"<td class='num'>{_pesos(r['pendiente']) if r.get('pendiente') else ''}</td></tr>"
        for r in recibos
    )
    cuerpo = f"""
      <p>Del {escape(desde)} al {escape(hasta)} · {len(recibos)} recibos ·
         {_pesos(facturado)} facturado · {_pesos(sin_cobrar)} sin cobrar.</p>
      <table>
        <tr><th>N.º</th><th>Fecha</th><th>Tipo</th><th>Cliente</th>
            <th class="num">Total</th><th class="num">Pendiente</th></tr>
        {filas}
      </table>
    """
    previsualizar(parent, "Libro de recibos", _pagina("Libro de recibos", cuerpo),
                  "Facturas")


def previsualizar_caja(parent, apuntes: list[dict], resumen: dict) -> None:
    """La libreta de caja: entradas, salidas y saldo."""
    if not apuntes:
        QMessageBox.information(parent, "Caja", "Todavía no has anotado nada.")
        return
    filas = "".join(
        f"<tr><td>{escape(a.get('fecha', ''))}</td>"
        f"<td>{escape(a.get('concepto', ''))}</td>"
        f"<td>{escape(a.get('categoria') or '')}</td>"
        f"<td class='num'>{('+ ' if a['monto_con_signo'] >= 0 else '− ')}"
        f"{_pesos(abs(a['monto_con_signo']))}</td></tr>"
        for a in apuntes
    )
    cuerpo = f"""
      <p>Saldo: <b>{_pesos(resumen.get('saldo'))}</b> ·
         este mes entró {_pesos(resumen.get('entra_mes'))},
         salió {_pesos(resumen.get('sale_mes'))}.</p>
      <table>
        <tr><th>Fecha</th><th>¿De qué?</th><th>Categoría</th>
            <th class="num">Movimiento</th></tr>
        {filas}
      </table>
    """
    previsualizar(parent, "Libreta de caja", _pagina("Caja", cuerpo), "Caja")


def previsualizar_pedidos(parent, pedidos: list[dict]) -> None:
    """La lista de pedidos pendientes (para tener a mano toda la semana)."""
    if not pedidos:
        QMessageBox.information(parent, "Pedidos", "No hay pedidos anotados.")
        return
    bloques = "".join(
        f"""<div style="margin-bottom:14px;padding-bottom:8px;border-bottom:1px solid #ccc;">
          <b>{escape(p['para_quien'])}</b> — {escape(p['tipo_etiqueta'])}
          {f" · para el {escape(p['fecha_limite_texto'])}" if p.get('fecha_limite_texto') else ''}
          {' · LISTO' if p.get('listo') else ''}
          <div class="lista" style="font-size:11pt;margin-top:4px;">{escape(p['detalle'])}</div>
          {f"<i>{escape(p['notas'])}</i>" if p.get('notas') else ''}
        </div>"""
        for p in pedidos
    )
    cuerpo = f"<p>{len(pedidos)} pedido(s).</p>{bloques}"
    previsualizar(parent, "Lista de pedidos", _pagina("Pedidos", cuerpo), "Pedidos")
