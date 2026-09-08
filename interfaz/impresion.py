"""Ver e imprimir los papeles sencillos de la app.

* `VistaPreviaPdf` — la ventana que muestra un PDF ya hecho con los botones
  Guardar PDF / Imprimir en papel / Cerrar siempre a la vista.

* `Reporte` — una lista para imprimir (bajo stock, clientes, recibos, pedidos)
  con la papelería de DM: membrete (logo + nombre + lema + contacto), un
  recuadro con el tipo de documento, adornos azules en las esquinas, marca de
  agua, tabla limpia, recuadro de totales opcional y «Página X de Y» al pie.
  Hoja carta. Se dibuja con `QTextDocument` + un `QPainter` que pinta los
  adornos y el pie en cada hoja — sin QtWebEngine.

Las FACTURAS de venta y los RECIBOS de abono van por su motor propio
(`facturas/impresora.py`), que dibuja la plantilla al milímetro.
"""

from __future__ import annotations

import os
import shutil
import tempfile
from datetime import datetime
from html import escape
from pathlib import Path

from PySide6.QtCore import QMarginsF, QPointF, QRectF, QSizeF, Qt, QUrl
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QImage,
    QLinearGradient,
    QPageLayout,
    QPageSize,
    QPainter,
    QPainterPath,
    QTextDocument,
)
from PySide6.QtPrintSupport import QPrintDialog, QPrinter
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from config import EMPRESA
from interfaz import iconos
from utils.recursos import ruta_recurso

_AZUL = "#2E7DFF"
_AZUL_OSCURO = "#1F4E9C"
_AZUL_CLARO = "#4C93FF"
_BORDE = "#C3CEE0"
_CEBRA = "#EEF3FC"
_TINTA = "#21252c"
_TENUE = "#5b6472"


# --------------------------------------------------------------- vista previa


class VistaPreviaPdf(QDialog):
    """Muestra un PDF ya generado con botones para imprimirlo o guardarlo, en
    una barra fija abajo que nunca se corta aunque el documento sea largo."""

    def __init__(self, ruta_pdf: str, titulo: str = "Vista previa",
                 al_imprimir=None, parent=None):
        super().__init__(parent)
        self._ruta = str(ruta_pdf)
        self._al_imprimir = al_imprimir
        self.setWindowTitle(titulo)

        disp = self.screen().availableGeometry() if self.screen() else None
        alto = min(940, int(disp.height() * 0.92)) if disp else 900
        ancho = min(820, int(disp.width() * 0.9)) if disp else 780
        self.resize(ancho, alto)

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

        barra = QFrame()
        barra.setObjectName("barraAcciones")
        pie = QHBoxLayout(barra)
        pie.setContentsMargins(14, 10, 14, 10)
        pie.setSpacing(10)

        b_cerrar = QPushButton("Cerrar")
        b_cerrar.clicked.connect(self.reject)
        pie.addWidget(b_cerrar)
        pie.addStretch(1)

        b_guardar = QPushButton("  Guardar PDF")
        b_guardar.setIcon(iconos.icono("facturas", "#C6D0E4", 18))
        b_guardar.setToolTip("Guardar una copia del PDF en el computador")
        b_guardar.clicked.connect(self._guardar)
        pie.addWidget(b_guardar)

        self.b_imprimir = QPushButton("  Imprimir en papel")
        self.b_imprimir.setObjectName("primario")
        self.b_imprimir.setIcon(iconos.icono("imprimir", "#FFFFFF", 18))
        self.b_imprimir.setMinimumHeight(38)
        self.b_imprimir.setToolTip("Abrir el cuadro de Windows para elegir la "
                                   "impresora y mandar a imprimir")
        self.b_imprimir.clicked.connect(self._imprimir)
        pie.addWidget(self.b_imprimir)

        lay.addWidget(barra)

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
            return
        QMessageBox.information(
            self, "Imprimir",
            "Para imprimir, guarda el PDF y ábrelo con el visor de Windows "
            "(ahí está el botón de la impresora).")


# --------------------------------------------------------------------- reportes


_ESTILO = f"""
  body {{ font-family: Arial, sans-serif; color: {_TINTA}; font-size: 10pt; }}
  .marca {{ font-size: 21pt; font-weight: bold; color: {_AZUL_OSCURO};
            letter-spacing: 2px; }}
  .lema {{ color: {_TENUE}; font-size: 8pt; letter-spacing: 1px; }}
  .contacto {{ color: {_TENUE}; font-size: 8.5pt; }}
  .cajadoc {{ border: 2px solid {_AZUL}; }}
  .cajadoc-rot {{ color: {_AZUL_OSCURO}; font-size: 11pt; font-weight: bold;
                  letter-spacing: 1px; }}
  .cajadoc-val {{ color: {_TENUE}; font-size: 8.5pt; }}
  .contexto {{ font-size: 9.5pt; color: #3a424e; }}
  table.datos {{ border-collapse: collapse; width: 100%; }}
  table.datos th {{ background: {_AZUL}; color: #ffffff; border: 1px solid {_AZUL};
                    padding: 6px 8px; text-align: left; font-size: 9pt;
                    font-weight: bold; }}
  table.datos td {{ border: 1px solid {_BORDE}; padding: 5px 8px; font-size: 9pt; }}
  td.num, th.num {{ text-align: right; }}
  table.tot {{ border-collapse: collapse; }}
  table.tot td {{ padding: 5px 12px; font-size: 9.5pt; border: 1px solid {_BORDE}; }}
  table.tot td.k {{ font-weight: bold; color: {_TINTA}; }}
  table.tot td.v {{ text-align: right; }}
  table.tot tr.grande td {{ background: {_AZUL}; color: #ffffff; border: 1px solid {_AZUL};
                            font-size: 11pt; font-weight: bold; }}
"""


def _telefono() -> str:
    tels = EMPRESA.get("telefonos") or []
    if not tels:
        return ""
    bruto = str(tels[0]).strip()
    if any(c in bruto for c in "+ -"):           # ya viene con formato
        return bruto
    d = "".join(c for c in bruto if c.isdigit())
    return f"{d[:3]} {d[3:6]} {d[6:]}" if len(d) == 10 else bruto


def _contacto() -> str:
    partes = [EMPRESA.get("ciudad"), EMPRESA.get("direccion")]
    tel = _telefono()
    linea = " · ".join(x for x in partes if x)
    if tel:
        linea = f"{linea}  ·  Tel. {tel}" if linea else f"Tel. {tel}"
    return linea


def _printer_carta() -> QPrinter:
    pr = QPrinter(QPrinter.PrinterMode.HighResolution)
    pr.setPageSize(QPageSize(QPageSize.PageSizeId.Letter))
    pr.setPageMargins(QMarginsF(0, 0, 0, 0), QPageLayout.Unit.Millimeter)
    pr.setFullPage(True)
    return pr


def _slug(texto: str) -> str:
    limpio = "".join(c if c.isalnum() else "_" for c in texto)
    return limpio.strip("_")[:40] or "lista"


_WM: QImage | None = None


def _marca_agua() -> QImage:
    global _WM
    if _WM is None:
        p = ruta_recurso("assets", "logo_emblema.png")
        if not p.exists():
            p = ruta_recurso("assets", "logo_factura.png")
        _WM = QImage(str(p))
    return _WM


def _adornos(painter: QPainter, w: float, h: float, mm) -> None:
    """Acentos azules en diagonal (arriba-izq y abajo-der) + marca de agua muy
    tenue. Se pintan en la unidad del dispositivo (píxeles de impresora)."""
    painter.save()
    painter.setPen(Qt.PenStyle.NoPen)

    grad = QLinearGradient(0, 0, mm(48), mm(25))
    grad.setColorAt(0.0, QColor(_AZUL_OSCURO))
    grad.setColorAt(1.0, QColor(_AZUL))

    def esquina():
        p1 = QPainterPath()
        p1.moveTo(0, 0)
        p1.lineTo(mm(48), 0)
        p1.lineTo(0, mm(25))
        p1.closeSubpath()
        painter.fillPath(p1, QBrush(grad))
        p2 = QPainterPath()
        p2.moveTo(0, 0)
        p2.lineTo(mm(27), 0)
        p2.lineTo(0, mm(14))
        p2.closeSubpath()
        c = QColor(_AZUL_CLARO)
        c.setAlpha(140)
        painter.fillPath(p2, c)

    esquina()                              # superior izquierda
    painter.save()
    painter.translate(w, h)
    painter.rotate(180)
    esquina()                              # inferior derecha
    painter.restore()
    painter.restore()

    wm = _marca_agua()
    if wm is not None and not wm.isNull():
        painter.save()
        painter.setOpacity(0.04)
        lado = mm(80)
        painter.drawImage(QRectF((w - lado) / 2, h * 0.46, lado, lado), wm)
        painter.restore()


def _pie(painter: QPainter, w: float, h: float, mm, pagina: int, total: int,
         subtitulo: str) -> None:
    painter.save()
    y = h - mm(16)
    painter.setPen(QColor(_BORDE))
    painter.drawLine(QPointF(mm(14), y), QPointF(w - mm(52), y))
    f = QFont("Arial")
    f.setPointSizeF(7.5)
    painter.setFont(f)
    painter.setPen(QColor("#777777"))
    caja = QRectF(mm(14), y + mm(1.5), w - mm(28), mm(9))
    izq = f"{EMPRESA.get('nombre', 'DM')} · {subtitulo}" if subtitulo else EMPRESA.get("nombre", "DM")
    painter.drawText(caja, int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), izq)
    painter.drawText(caja, int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter),
                     f"Página {pagina} de {total}")
    painter.restore()


def _imprimir_documento(doc: QTextDocument, printer: QPrinter, subtitulo: str = "") -> None:
    """Dibuja `doc` en `printer` (PDF o impresora real) hoja por hoja, poniendo
    los adornos de DM y «Página X de Y» en cada una.

    El `QTextDocument` maqueta a 96 ppp; la impresora trabaja a su resolución
    real (p. ej. 1200 ppp). Por eso el contenido se pinta con la escala
    `res/96` y los adornos/pie en píxeles de dispositivo, sin escalar."""
    doc = doc.clone()
    painter = QPainter()
    if not painter.begin(printer):
        return
    try:
        res = printer.resolution()

        def mm(v):
            return v / 25.4 * res

        factor = res / 96.0
        hoja = printer.paperRect(QPrinter.Unit.DevicePixel)
        w, h = hoja.width(), hoja.height()
        mx, mtop, mbot = mm(14), mm(18), mm(20)

        # área de contenido en unidades del documento (96 ppp)
        cont_w = (w - 2 * mx) / factor
        cont_h = (h - mtop - mbot) / factor
        doc.setPageSize(QSizeF(cont_w, cont_h))
        total = max(1, doc.pageCount())

        for i in range(total):
            if i:
                printer.newPage()
            _adornos(painter, w, h, mm)

            painter.save()
            painter.translate(mx, mtop)
            painter.scale(factor, factor)
            painter.translate(0, -cont_h * i)
            painter.setClipRect(QRectF(0, cont_h * i, cont_w, cont_h))
            doc.drawContents(painter)
            painter.restore()

            _pie(painter, w, h, mm, i + 1, total, subtitulo)
    finally:
        painter.end()


class Reporte:
    """Una lista lista para ver e imprimir, con la papelería de DM.

        rep = Reporte("Clientes", ["Nombre", "Teléfono"], filas,
                      etiqueta_tipo="CLIENTES", resumen="12 en total")
        ver_reporte(self, rep, "Lista de clientes")
    """

    def __init__(self, titulo: str, encabezados: list[str], filas: list[list], *,
                 etiqueta_tipo: str = "", resumen: str = "",
                 columnas_numero: set[int] = frozenset(),
                 caja_totales: list[tuple[str, str]] | None = None):
        self._titulo = titulo
        self._doc = QTextDocument()
        self._doc.setDocumentMargin(0)
        img = QImage(str(ruta_recurso("assets", "logo_factura.png")))
        self._con_logo = not img.isNull()
        if self._con_logo:
            self._doc.addResource(
                QTextDocument.ResourceType.ImageResource, QUrl("dm-logo"), img)
        etiqueta = etiqueta_tipo or titulo.upper()[:22]
        self._doc.setHtml(self._html(titulo, etiqueta, encabezados, filas,
                                     resumen, set(columnas_numero), caja_totales))

    # ------------------------------------------------------------------ salida

    def a_pdf_temporal(self) -> str:
        ruta = os.path.join(tempfile.gettempdir(), f"DM_{_slug(self._titulo)}.pdf")
        pr = _printer_carta()
        pr.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
        pr.setOutputFileName(ruta)
        _imprimir_documento(self._doc, pr, self._titulo)
        return ruta

    def imprimir(self, ventana_padre=None) -> None:
        pr = _printer_carta()
        dlg = QPrintDialog(pr, ventana_padre)
        dlg.setWindowTitle(f"Imprimir · {self._titulo}")
        if dlg.exec() != QPrintDialog.DialogCode.Accepted:
            return
        _imprimir_documento(self._doc, pr, self._titulo)

    # ------------------------------------------------------------------ armado

    def _html(self, titulo: str, etiqueta: str, encabezados: list[str],
              filas: list[list], resumen: str, num: set[int],
              caja_totales: list[tuple[str, str]] | None) -> str:
        ahora = datetime.now().strftime("%d/%m/%Y")
        empresa = escape(str(EMPRESA.get("nombre", "DM")))
        lema = escape(str(EMPRESA.get("lema", "")))
        lema_html = f'<span class="lema">{lema}</span><br>' if lema else ""
        contacto = escape(_contacto())
        logo = ('<td width="66" valign="middle">'
                '<img src="dm-logo" width="54" height="54"></td>'
                if self._con_logo else "")

        ths = "".join(
            f'<th class="num">{escape(h)}</th>' if i in num else f"<th>{escape(h)}</th>"
            for i, h in enumerate(encabezados))
        cuerpo = []
        for j, fila in enumerate(filas):
            fondo = f' bgcolor="{_CEBRA}"' if j % 2 else ""
            celdas = "".join(
                f'<td class="num">{escape(str(v))}</td>' if i in num
                else f"<td>{escape(str(v))}</td>"
                for i, v in enumerate(fila))
            cuerpo.append(f"<tr{fondo}>{celdas}</tr>")

        tot_html = ""
        if caja_totales:
            filas_t = "".join(
                f'<tr{" class=grande" if k == len(caja_totales) - 1 else ""}>'
                f'<td class="k">{escape(et)}</td><td class="v">{escape(val)}</td></tr>'
                for k, (et, val) in enumerate(caja_totales))
            tot_html = (f'<table class="tot" align="right" cellspacing="0" '
                        f'cellpadding="6">{filas_t}</table>')

        return f"""<html><head><meta charset="utf-8"><style>{_ESTILO}</style></head><body>
          <table width="100%" cellspacing="0" cellpadding="0"><tr>
            {logo}
            <td valign="middle">
              <span class="marca">{empresa}</span><br>
              {lema_html}
              <span class="contacto">{contacto}</span>
            </td>
            <td valign="middle" align="right" width="185">
              <table class="cajadoc" width="175" cellspacing="0" cellpadding="8">
                <tr><td align="center">
                  <span class="cajadoc-rot">{escape(etiqueta)}</span><br>
                  <span class="cajadoc-val">{escape(ahora)}</span>
                </td></tr>
              </table>
            </td>
          </tr></table>
          <hr>
          {f'<p class="contexto">{escape(resumen)}</p>' if resumen else ''}
          <p></p>
          <table class="datos" width="100%" cellspacing="0" cellpadding="6">
            <thead><tr>{ths}</tr></thead>
            {''.join(cuerpo)}
          </table>
          <p></p>
          {tot_html}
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
