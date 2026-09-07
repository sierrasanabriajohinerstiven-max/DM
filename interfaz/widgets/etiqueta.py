"""Etiquetas de texto con comportamiento especial."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QFontMetrics, QPainter
from PySide6.QtWidgets import QLabel


class EtiquetaCorta(QLabel):
    """Muestra el texto en una sola línea y, si no cabe, lo corta con «…».
    El texto completo queda siempre en el tooltip.

    Se usa en celdas estrechas (el carrito de Vender) donde un nombre largo
    partía la fila en dos.
    """

    def __init__(self, texto: str = "", parent=None):
        super().__init__(parent)
        self._texto_completo = ""
        self.setWordWrap(False)
        self.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        self.establecer(texto)

    def establecer(self, texto: str) -> None:
        self._texto_completo = texto or ""
        self.setToolTip(self._texto_completo)
        self.update()

    def text(self) -> str:  # noqa: D102 — coherencia con QLabel
        return self._texto_completo

    def paintEvent(self, _event) -> None:
        pintor = QPainter(self)
        pintor.setPen(self.palette().color(self.foregroundRole()))
        metrica = QFontMetrics(self.font())
        area = self.contentsRect()
        recorte = metrica.elidedText(
            self._texto_completo, Qt.TextElideMode.ElideRight, area.width())
        pintor.drawText(area, int(self.alignment() | Qt.AlignmentFlag.AlignVCenter), recorte)
