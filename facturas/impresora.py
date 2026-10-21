"""El motor que convierte los datos de un documento en un PDF o en papel.

USO
---
    motor = MotorFacturas()                 # una sola instancia, vive con la ventana
    motor.exportar_pdf(datos, ruta, al_terminar=..., al_fallar=...)
    motor.imprimir(datos)                    # abre el diálogo de impresión

`datos` es el dict que ya devuelven los controllers (`ok`, `empresa`, `items`,
`consecutivo`, …). Si trae `tipo_documento == "abono"` se dibuja el recibo de
abono; si no, la factura de venta (con paginación si hay más de 24 ítems).

CÓMO
----
Un QWebEngineView oculto carga `assets/factura/factura.html` una sola vez. Cada
documento se dibuja llamando por JavaScript a `window.__render_factura(datos)`,
se espera un instante a que el navegador haga el cálculo del texto largo y la
maquetación, y entonces se manda a `printToPdf` / `print` con hoja carta y
márgenes al borde.

Todo el detalle feo de impresoras reales que rechazan margen cero
(`_margenes_al_borde`) se conserva del `views/app_bridge.py` viejo.
"""

from __future__ import annotations

import json
import logging
from typing import Callable

from PySide6.QtCore import QMarginsF, QObject, QTimer, QUrl, Signal
from PySide6.QtGui import QPageLayout, QPageSize
from PySide6.QtPrintSupport import QPrintDialog, QPrinter
from PySide6.QtWidgets import QMessageBox
from PySide6.QtWebEngineWidgets import QWebEngineView

from utils.recursos import ruta_recurso

log = logging.getLogger("dm.impresion")

PLANTILLA = ruta_recurso("assets", "factura", "factura.html")

# Tras dibujar, se le da al navegador este respiro para calcular el encogido del
# texto largo (que mide con canvas) y maquetar antes de capturar la hoja.
MS_MAQUETACION = 150


def hoja_carta() -> QPageLayout:
    """La plantilla dibuja la carta al milímetro: Qt no puede imponer ni A4 ni
    márgenes propios."""
    return QPageLayout(
        QPageSize(QPageSize.PageSizeId.Letter),
        QPageLayout.Orientation.Portrait,
        QMarginsF(0, 0, 0, 0),
    )


class MotorFacturas(QObject):
    #: se emite cuando termina un printToPdf: (ruta, ok)
    pdf_listo = Signal(str, bool)

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)
        self._vista = QWebEngineView()          # nunca se hace show()
        self._lista = False
        # La plantilla no cargo (falta el archivo, instalacion danada): hay que decirlo,
        # no quedarse esperando para siempre como si no hubiera pasado nada.
        self._fallo = False
        # (que hacer cuando cargue, que hacer si no carga)
        self._pendiente: list[tuple[Callable[[], None], Callable[[], None] | None]] = []
        self._printer: QPrinter | None = None

        self._vista.loadFinished.connect(self._al_cargar)
        self._vista.page().pdfPrintingFinished.connect(self._al_terminar_pdf)
        self._vista.load(QUrl.fromLocalFile(str(PLANTILLA)))

    # ------------------------------------------------------------------ carga

    def _al_cargar(self, ok: bool) -> None:
        pendientes, self._pendiente = self._pendiente, []
        if not ok:
            log.error("No se pudo cargar la plantilla de factura: %s", PLANTILLA)
            self._fallo = True
            for _accion, al_fallar in pendientes:
                if al_fallar:
                    al_fallar()
            return
        self._lista = True
        for accion, _al_fallar in pendientes:
            accion()

    def _cuando_lista(self, accion: Callable[[], None],
                      al_fallar: Callable[[], None] | None = None) -> None:
        if self._lista:
            accion()
        elif self._fallo:
            if al_fallar:
                al_fallar()
        else:
            self._pendiente.append((accion, al_fallar))

    def _dibujar(self, datos: dict, luego: Callable[[], None]) -> None:
        carga = json.dumps(datos, ensure_ascii=False)
        # runJavaScript(script, worldId, callback): en esta versión de PySide6 no
        # existe el atajo de 2 argumentos (script, callback).
        self._vista.page().runJavaScript(
            f"window.__render_factura({carga});",
            0,
            lambda _=None: QTimer.singleShot(MS_MAQUETACION, luego),
        )

    # ------------------------------------------------------------------ PDF

    def exportar_pdf(
        self,
        datos: dict,
        ruta: str,
        *,
        al_terminar: Callable[[str], None] | None = None,
        al_fallar: Callable[[str], None] | None = None,
    ) -> None:
        ruta = str(ruta)
        if not ruta.lower().endswith(".pdf"):
            ruta += ".pdf"

        def _resultado(ruta_hecha: str, ok: bool) -> None:
            self.pdf_listo.disconnect(_resultado)
            if ok and al_terminar:
                al_terminar(ruta_hecha)
            elif not ok and al_fallar:
                al_fallar("No se pudo generar el PDF de la factura.")

        self.pdf_listo.connect(_resultado)
        self._cuando_lista(
            lambda: self._dibujar(
                datos,
                lambda: self._vista.page().printToPdf(ruta, hoja_carta()),
            ),
            al_fallar=lambda: self.pdf_listo.emit(ruta, False),
        )

    def _al_terminar_pdf(self, ruta: str, ok: bool) -> None:
        if ok:
            log.info("PDF de factura generado: %s", ruta)
        else:
            log.error("printToPdf falló para %s", ruta)
        self.pdf_listo.emit(ruta, ok)

    # ------------------------------------------------------------------ papel

    def imprimir(self, datos: dict, ventana_padre=None) -> None:
        if self._fallo:
            QMessageBox.warning(
                ventana_padre, "Imprimir",
                "No se pudo cargar la plantilla de la factura (falta un archivo del programa). "
                "Reinstala DM para repararlo.")
            return
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        printer.setPageSize(QPageSize(QPageSize.PageSizeId.Letter))
        dialogo = QPrintDialog(printer, ventana_padre)
        if dialogo.exec() != QPrintDialog.DialogCode.Accepted:
            log.info("El usuario canceló el diálogo de impresión.")
            return

        # Después del diálogo y no antes: al elegir impresora, Qt rehace la
        # disposición de página con la del equipo elegido y se lleva por delante
        # cualquier margen puesto de antemano.
        self._margenes_al_borde(printer)
        self._printer = printer  # imprimir es asíncrono: hay que sostenerlo vivo
        self._vista.page().printFinished.connect(self._al_terminar_papel)
        self._cuando_lista(
            lambda: self._dibujar(datos, lambda: self._vista.print(printer))
        )

    def _al_terminar_papel(self, ok: bool) -> None:
        self._vista.page().printFinished.disconnect(self._al_terminar_papel)
        if not ok:
            log.error("La impresión de la factura terminó con error. %s",
                      self._describir(self._printer))
        self._printer = None

    def _margenes_al_borde(self, printer: QPrinter) -> None:
        """Deja la factura dueña de toda la hoja. Casi ninguna impresora de tinta
        acepta margen cero en papel normal: si lo rechaza, se pasa a hoja
        completa, que es justo el modo para cuando uno pinta la página entera."""
        if printer.setPageMargins(QMarginsF(0, 0, 0, 0), QPageLayout.Unit.Millimeter):
            return
        log.warning("La impresora rechazó los márgenes de cero; se pasa a hoja completa. %s",
                    self._describir(printer))
        printer.setFullPage(True)

    @staticmethod
    def _describir(printer: QPrinter | None) -> str:
        if printer is None:
            return "<sin impresora>"
        try:
            return (f"impresora={printer.printerName()!r} valida={printer.isValid()} "
                    f"resolucion={printer.resolution()}")
        except Exception as e:  # noqa: BLE001
            return f"<no se pudo describir: {e}>"
