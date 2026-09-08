"""Ventana para ver una factura o un recibo antes de imprimirlo.

Las facturas y los recibos se dibujan con su propio motor (`facturas/impresora.py`,
un WebView oculto con la plantilla al milímetro, hoja carta). Aquí solo está la
ventanita que muestra ese PDF ya hecho, con los botones de imprimir y guardar.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)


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
