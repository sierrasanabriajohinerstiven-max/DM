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

from datetime import date
from html import escape

from PySide6.QtCore import QMarginsF
from PySide6.QtGui import QPageLayout, QPageSize, QTextDocument
from PySide6.QtPrintSupport import QPrinter, QPrintPreviewDialog
from PySide6.QtWidgets import QFileDialog, QMessageBox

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
