"""Ver e imprimir los papeles sencillos de la app.

Dos cosas viven aquí:

* `VistaPreviaPdf` — la ventanita que muestra un PDF ya hecho (una factura, un
  recibo, una lista) con los botones de Guardar PDF / Imprimir / Cerrar. Nada
  más: sin barras de zoom ni de configuración de página.

* `Reporte` — una lista para imprimir (bajo stock, clientes, recibos, pedidos):
  logo DM, título, fecha y una tabla, en hoja carta. Se dibuja con
  `QTextDocument` (no con el WebView de las facturas): una lista es solo un
  título y una tabla, así que no hace falta arrastrar QtWebEngine para esto.

Las FACTURAS y los RECIBOS sí van por su motor propio (`facturas/impresora.py`),
que dibuja la plantilla al milímetro.
"""

from __future__ import annotations

import os
import shutil
import tempfile
from datetime import date
from html import escape
from pathlib import Path

from PySide6.QtCore import QMarginsF, Qt, QUrl
from PySide6.QtGui import QImage, QPageLayout, QPageSize, QTextDocument
from PySide6.QtPrintSupport import QPrintDialog, QPrinter
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from config import EMPRESA
from utils.recursos import ruta_recurso

_AZUL = "#2E7DFF"
_AZUL_OSCURO = "#1F4E9C"


class VistaPreviaPdf(QDialog):
    """Muestra un PDF ya generado (una factura, un recibo, una lista) con
    botones para imprimirlo o guardarlo. Así el usuario lo VE antes de gastar
    papel."""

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


# --------------------------------------------------------------------- reportes

_ESTILO = f"""
  body {{ font-family: Arial, sans-serif; color: #1b1b1b; font-size: 10.5pt; }}
  h1 {{ font-size: 15pt; margin: 0; color: {_AZUL_OSCURO}; }}
  .sub {{ color: #555; font-size: 9pt; }}
  .resumen {{ font-size: 10pt; }}
  table.datos {{ border-collapse: collapse; width: 100%; }}
  table.datos th {{ background: {_AZUL}; color: #ffffff; border: 1px solid {_AZUL};
                    padding: 5px 7px; text-align: left; font-size: 9.5pt; }}
  table.datos td {{ border: 1px solid #b9c4d6; padding: 5px 7px; font-size: 9.5pt; }}
  .num {{ text-align: right; }}
  .pie {{ color: #8a8a8a; font-size: 8pt; }}
"""


def _printer_carta() -> QPrinter:
    pr = QPrinter(QPrinter.PrinterMode.HighResolution)
    pr.setPageSize(QPageSize(QPageSize.PageSizeId.Letter))
    pr.setPageMargins(QMarginsF(14, 14, 14, 16), QPageLayout.Unit.Millimeter)
    return pr


def _slug(texto: str) -> str:
    limpio = "".join(c if c.isalnum() else "_" for c in texto)
    return limpio.strip("_")[:40] or "lista"


class Reporte:
    """Una lista lista para ver e imprimir: logo DM, título, fecha y la tabla.
    Siempre hoja carta.

        rep = Reporte("Clientes", ["Nombre", "Teléfono"], filas, resumen="12 en total")
        ver_reporte(self, rep, "Lista de clientes")
    """

    def __init__(self, titulo: str, encabezados: list[str],
                 filas: list[list], *, resumen: str = "",
                 columnas_numero: set[int] = frozenset()):
        self._titulo = titulo
        self._doc = QTextDocument()
        self._doc.setDocumentMargin(0)
        img = QImage(str(ruta_recurso("assets", "logo_factura.png")))
        self._con_logo = not img.isNull()
        if self._con_logo:
            self._doc.addResource(
                QTextDocument.ResourceType.ImageResource, QUrl("dm-logo"), img)
        self._doc.setHtml(
            self._html(titulo, encabezados, filas, resumen, set(columnas_numero)))

    # ------------------------------------------------------------------ salida

    def a_pdf_temporal(self) -> str:
        ruta = os.path.join(tempfile.gettempdir(), f"DM_{_slug(self._titulo)}.pdf")
        pr = _printer_carta()
        pr.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
        pr.setOutputFileName(ruta)
        self._doc.print_(pr)
        return ruta

    def imprimir(self, ventana_padre=None) -> None:
        pr = _printer_carta()
        dlg = QPrintDialog(pr, ventana_padre)
        dlg.setWindowTitle(f"Imprimir · {self._titulo}")
        if dlg.exec() != QPrintDialog.DialogCode.Accepted:
            return
        self._doc.print_(pr)

    # ------------------------------------------------------------------ armado

    def _html(self, titulo: str, encabezados: list[str], filas: list[list],
              resumen: str, num: set[int]) -> str:
        hoy = date.today().strftime("%d/%m/%Y")
        empresa = escape(str(EMPRESA.get("nombre", "DM")))
        lugar = escape(", ".join(
            x for x in (EMPRESA.get("direccion"), EMPRESA.get("ciudad")) if x))
        logo = ('<img src="dm-logo" width="46" height="46">'
                if self._con_logo else "")

        ths = "".join(
            f'<th class="num">{escape(h)}</th>' if i in num else f"<th>{escape(h)}</th>"
            for i, h in enumerate(encabezados))
        trs = []
        for fila in filas:
            celdas = "".join(
                f'<td class="num">{escape(str(v))}</td>' if i in num
                else f"<td>{escape(str(v))}</td>"
                for i, v in enumerate(fila))
            trs.append(f"<tr>{celdas}</tr>")

        resumen_html = f'<p class="resumen">{escape(resumen)}</p>' if resumen else ""
        return f"""<html><head><style>{_ESTILO}</style></head><body>
          <table width="100%"><tr>
            <td width="58" valign="middle">{logo}</td>
            <td valign="middle">
              <h1>{empresa} &nbsp;·&nbsp; {escape(titulo)}</h1>
              <p class="sub">{lugar}{' &nbsp;·&nbsp; ' if lugar else ''}Impreso el {hoy}</p>
            </td>
          </tr></table>
          <p>&nbsp;</p>
          {resumen_html}
          <table class="datos" width="100%" border="1" cellspacing="0" cellpadding="5">
            <tr>{ths}</tr>
            {''.join(trs)}
          </table>
          <p class="pie">Documento interno de {empresa}.</p>
        </body></html>"""


def ver_reporte(parent, reporte: Reporte, titulo_ventana: str) -> None:
    """Genera el PDF del reporte y lo abre en la vista previa, desde donde se
    imprime o se guarda."""
    ruta = reporte.a_pdf_temporal()
    VistaPreviaPdf(
        ruta, titulo_ventana,
        al_imprimir=lambda: reporte.imprimir(parent),
        parent=parent,
    ).exec()
