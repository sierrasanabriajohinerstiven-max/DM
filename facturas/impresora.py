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
from collections import deque
from pathlib import Path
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

# Si QtWebEngine no contesta en este tiempo, el trabajo se da por fallido y sigue la cola.
TIEMPO_MAXIMO_TRABAJO_MS = 60_000

# Reintentos de la carga de la plantilla antes de darla por perdida, y pausa entre ellos.
MAX_REINTENTOS_CARGA = 2
PAUSA_REINTENTO_MS = 500


def hoja_carta() -> QPageLayout:
    """La plantilla dibuja la carta al milímetro: Qt no puede imponer ni A4 ni
    márgenes propios."""
    return QPageLayout(
        QPageSize(QPageSize.PageSizeId.Letter),
        QPageLayout.Orientation.Portrait,
        QMarginsF(0, 0, 0, 0),
    )


class MotorFacturas(QObject):
    """Genera PDF y papel con UNA sola página web oculta.

    Como la página es una sola, los trabajos se hacen UNO A LA VEZ, en el orden en que se
    piden: dibujar un documento mientras el anterior sigue imprimiéndose mezclaba los
    datos (el PDF de un cliente salía con los de otro) y los dos terminaban en error.
    Cada trabajo tiene un vigilante de tiempo: si QtWebEngine no contesta, se da por
    fallido y sigue el siguiente en vez de bloquear la cola para siempre."""

    #: se emite cuando termina un printToPdf: (ruta, ok)
    pdf_listo = Signal(str, bool)

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)
        self._vista = QWebEngineView()          # nunca se hace show()
        self._lista = False
        # La plantilla no cargo (falta el archivo, instalacion danada): hay que decirlo,
        # no quedarse esperando para siempre como si no hubiera pasado nada.
        self._fallo = False
        self._printer: QPrinter | None = None

        # Cola de trabajos: (iniciar, fallar). `iniciar(terminar)` empieza el trabajo y
        # llama a `terminar()` cuando acaba; `fallar()` se llama si no se puede hacer.
        self._cola: deque[tuple[Callable[[Callable[[], None]], None], Callable[[], None]]] = deque()
        self._actual: tuple[int, Callable[[], None]] | None = None   # (numero, fallar) del que esta en marcha
        self._numero = 0
        self._pdf_en_curso: tuple[str, Callable[[bool], None]] | None = None
        self._papel_en_curso: Callable[[bool], None] | None = None
        self._vigilante = QTimer(self)
        self._vigilante.setSingleShot(True)
        self._vigilante.timeout.connect(self._se_colgo)

        self._intentos_carga = 0
        self._vista.loadFinished.connect(self._al_cargar)
        self._vista.page().renderProcessTerminated.connect(self._al_morir_render)
        self._vista.page().pdfPrintingFinished.connect(self._al_terminar_pdf)
        # printFinished es de la VISTA (QWebEngineView), no de la pagina: conectarlo en la pagina
        # lanzaba AttributeError justo al imprimir y la impresion en papel no funcionaba.
        self._vista.printFinished.connect(self._al_terminar_papel)
        self._cargar()

    # ------------------------------------------------------------------ carga

    def _cargar(self) -> None:
        self._vista.load(QUrl.fromLocalFile(str(PLANTILLA)))

    def _al_cargar(self, ok: bool) -> None:
        if ok:
            self._intentos_carga = 0
            self._lista = True
            self._avanzar()
            return
        # Una carga puede fallar de forma pasajera (el motor de Chromium arrancando, el
        # equipo ocupado): se reintenta un par de veces ANTES de dar la plantilla por
        # perdida, porque una vez dada por perdida la impresion queda muerta hasta reiniciar.
        # Si el archivo directamente no existe, no tiene sentido reintentar.
        if Path(PLANTILLA).exists() and self._intentos_carga < MAX_REINTENTOS_CARGA:
            self._intentos_carga += 1
            log.warning("La plantilla de factura no cargó (intento %d de %d): %s",
                        self._intentos_carga, MAX_REINTENTOS_CARGA + 1, PLANTILLA)
            QTimer.singleShot(PAUSA_REINTENTO_MS, self._cargar)
            return
        log.error("No se pudo cargar la plantilla de factura: %s", PLANTILLA)
        self._fallo = True
        self._avanzar()

    def _al_morir_render(self, estado, codigo: int) -> None:
        """El proceso que dibuja las paginas se cayo (memoria, antivirus, un fallo de Chromium).
        El trabajo en marcha se da por fallido y se vuelve a cargar la plantilla: sin esto,
        todo lo que se pidiera despues esperaba a un proceso que ya no existia."""
        log.error("El proceso de render de QtWebEngine terminó (%s, código %s); se recarga la plantilla",
                  getattr(estado, "name", estado), codigo)
        self._lista = False
        self._fallo = False
        self._intentos_carga = 0
        self._pdf_en_curso = None
        self._papel_en_curso = None
        if self._actual is not None:
            numero, fallar = self._actual
            self._liberar(numero)
            fallar()
        self._cargar()

    # ------------------------------------------------------------------ cola

    def _encolar(self, iniciar, fallar) -> None:
        self._cola.append((iniciar, fallar))
        self._avanzar()

    def _avanzar(self) -> None:
        if self._actual is not None or not self._cola:
            return
        if self._fallo:
            pendientes, self._cola = list(self._cola), deque()
            for _iniciar, fallar in pendientes:
                fallar()
            return
        if not self._lista:
            return                       # _al_cargar vuelve a llamar cuando cargue la plantilla
        iniciar, fallar = self._cola.popleft()
        self._numero += 1
        numero = self._numero
        self._actual = (numero, fallar)
        self._vigilante.start(TIEMPO_MAXIMO_TRABAJO_MS)
        try:
            iniciar(lambda: self._liberar(numero))
        except Exception:  # noqa: BLE001
            log.exception("No se pudo iniciar el trabajo de impresión")
            self._liberar(numero)
            fallar()

    def _liberar(self, numero: int) -> None:
        if self._actual is None or self._actual[0] != numero:
            return                       # un aviso tardio de un trabajo que ya se dio por perdido
        self._actual = None
        self._vigilante.stop()
        QTimer.singleShot(0, self._avanzar)

    def _se_colgo(self) -> None:
        if self._actual is None:
            return
        numero, fallar = self._actual
        log.error("QtWebEngine no respondió en %d s; se descarta el trabajo y sigue la cola",
                  TIEMPO_MAXIMO_TRABAJO_MS // 1000)
        self._pdf_en_curso = None
        self._papel_en_curso = None
        self._liberar(numero)
        fallar()

    def _vigente(self, numero: int) -> bool:
        return self._actual is not None and self._actual[0] == numero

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

        def fallo() -> None:
            if al_fallar:
                al_fallar("No se pudo generar el PDF de la factura.")
            self.pdf_listo.emit(ruta, False)

        def iniciar(terminar: Callable[[], None]) -> None:
            numero = self._actual[0]

            def fin(ok: bool) -> None:
                self._pdf_en_curso = None
                terminar()
                if ok:
                    if al_terminar:
                        al_terminar(ruta)
                else:
                    fallo()

            self._pdf_en_curso = (ruta, fin)
            self._dibujar(
                datos,
                lambda: self._vista.page().printToPdf(ruta, hoja_carta()) if self._vigente(numero) else None,
            )

        self._encolar(iniciar, fallo)

    def _al_terminar_pdf(self, ruta: str, ok: bool) -> None:
        if ok:
            log.info("PDF de factura generado: %s", ruta)
        else:
            log.error("printToPdf falló para %s", ruta)
        en_curso = self._pdf_en_curso
        if en_curso is not None and en_curso[0] == ruta:
            en_curso[1](ok)
        self.pdf_listo.emit(ruta, ok)

    # ------------------------------------------------------------------ papel

    def imprimir(self, datos: dict, ventana_padre=None) -> None:
        """Pregunta en qué impresora y manda el documento."""
        if self._fallo:
            self._avisar_plantilla(ventana_padre)
            return
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        printer.setPageSize(QPageSize(QPageSize.PageSizeId.Letter))
        dialogo = QPrintDialog(printer, ventana_padre)
        if dialogo.exec() != QPrintDialog.DialogCode.Accepted:
            log.info("El usuario canceló el diálogo de impresión.")
            return
        self.imprimir_en(printer, datos, ventana_padre)

    def imprimir_en(self, printer: QPrinter, datos: dict, ventana_padre=None,
                    al_terminar: Callable[[bool], None] | None = None) -> None:
        """Manda el documento a una impresora YA elegida. Separado de `imprimir` para poder
        usarlo (y probarlo) sin el diálogo: con un QPrinter en formato PDF recorre el mismo
        camino que una impresora de verdad. `al_terminar(ok)` avisa cómo terminó."""
        if self._fallo:
            self._avisar_plantilla(ventana_padre)
            if al_terminar:
                al_terminar(False)
            return

        # Después del diálogo y no antes: al elegir impresora, Qt rehace la
        # disposición de página con la del equipo elegido y se lleva por delante
        # cualquier margen puesto de antemano.
        self._margenes_al_borde(printer)

        def fallo() -> None:
            QMessageBox.warning(ventana_padre, "Imprimir", "No se pudo preparar la factura para imprimir.")
            if al_terminar:
                al_terminar(False)

        def iniciar(terminar: Callable[[], None]) -> None:
            numero = self._actual[0]
            self._printer = printer  # imprimir es asíncrono: hay que sostenerlo vivo

            def fin(ok: bool) -> None:
                self._papel_en_curso = None
                if not ok:
                    log.error("La impresión de la factura terminó con error. %s", self._describir(self._printer))
                self._printer = None
                terminar()
                if al_terminar:
                    al_terminar(ok)

            self._papel_en_curso = fin
            self._dibujar(datos, lambda: self._vista.print(printer) if self._vigente(numero) else None)

        self._encolar(iniciar, fallo)

    @staticmethod
    def _avisar_plantilla(ventana_padre) -> None:
        QMessageBox.warning(
            ventana_padre, "Imprimir",
            "No se pudo cargar la plantilla de la factura (falta un archivo del programa). "
            "Reinstala DM para repararlo.")

    def _al_terminar_papel(self, ok: bool) -> None:
        fin = self._papel_en_curso
        if fin is not None:
            fin(ok)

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
