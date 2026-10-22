"""Avisos flotantes (toasts): mensajes cortos que aparecen abajo a la derecha,
confirman una acción y se van solos.

Uso:  self.window().avisar("Producto guardado")            # éxito
      self.window().avisar("No se pudo borrar", "error")
"""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPoint, QPropertyAnimation, Qt, QTimer
from PySide6.QtWidgets import QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QWidget
from shiboken6 import isValid

from interfaz import tema

# tipo -> (símbolo, color del símbolo, fondo del círculo)
_ESTILOS = {
    "ok": ("✓", tema.EXITO, tema.EXITO_FONDO),
    "info": ("i", tema.TEXTO_MARCA, tema.MARCA_SUAVE),
    "aviso": ("!", tema.ADVERTENCIA, tema.ADVERTENCIA_FONDO),
    "error": ("×", tema.PELIGRO, tema.PELIGRO_FONDO),
}

ANCHO_AVISO = 340
MAXIMO_SIMULTANEOS = 3


class _Toast(QFrame):
    def __init__(self, texto: str, tipo: str, parent: QWidget):
        super().__init__(parent)
        simbolo, color, fondo = _ESTILOS.get(tipo, _ESTILOS["info"])
        self.setObjectName("aviso")
        self.setStyleSheet(
            f"QFrame#aviso {{ background: {tema.SUPERFICIE_2}; border: 1px solid {tema.BORDE_FUERTE};"
            f"border-radius: 16px; }}")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 12, 18, 12)
        lay.setSpacing(12)
        icono = QLabel(simbolo)
        icono.setFixedSize(30, 30)
        icono.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icono.setStyleSheet(f"background: {fondo}; color: {color}; border: 1px solid {color};"
                            "border-radius: 15px; font-size: 13pt; font-weight: 700;")
        lay.addWidget(icono, 0, Qt.AlignmentFlag.AlignTop)
        self._texto = QLabel(texto)
        self._texto.setWordWrap(True)
        self._texto.setStyleSheet("background: transparent; border: none; font-weight: 600;")
        lay.addWidget(self._texto, 1)
        self.setFixedWidth(ANCHO_AVISO)
        self.setFixedHeight(max(54, lay.heightForWidth(ANCHO_AVISO)))
        self._efecto = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._efecto)

    def text(self) -> str:
        return self._texto.text()

    def aparecer_en(self, x: int, y: int, ms_visible: int = 3200) -> None:
        self.y_final = y                      # donde se queda; mientras se mueve, y() no sirve para apilar
        self.move(x, y + 16)
        self.show()
        self._anim_in = QPropertyAnimation(self._efecto, b"opacity", self)
        self._anim_in.setDuration(160)
        self._anim_in.setStartValue(0.0)
        self._anim_in.setEndValue(1.0)
        self._mov = QPropertyAnimation(self, b"pos", self)
        self._mov.setDuration(200)
        self._mov.setStartValue(self.pos())
        self._mov.setEndValue(QPoint(self.x(), self.y() - 16))
        self._mov.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim_in.start()
        self._mov.start()
        QTimer.singleShot(ms_visible, self._desaparecer)

    def deslizar_a(self, y: int) -> None:
        """Lleva un aviso ya visible a otra altura (cuando otro se retira y deja un hueco)."""
        if y == self.y_final:
            return
        self.y_final = y
        if hasattr(self, "_mov"):
            self._mov.stop()
        self._mov = QPropertyAnimation(self, b"pos", self)
        self._mov.setDuration(150)
        self._mov.setEndValue(QPoint(self.x(), y))
        self._mov.start()

    def _desaparecer(self) -> None:
        self._anim_out = QPropertyAnimation(self._efecto, b"opacity", self)
        self._anim_out.setDuration(220)
        self._anim_out.setStartValue(1.0)
        self._anim_out.setEndValue(0.0)
        self._anim_out.finished.connect(self.deleteLater)
        self._anim_out.start()


class GestorAvisos:
    """Vive en la ventana principal. Apila los toasts abajo a la derecha."""

    def __init__(self, ventana: QWidget):
        self._ventana = ventana
        self._vivos: list[_Toast] = []

    def avisar(self, texto: str, tipo: str = "ok", ms: int = 3200) -> None:
        t = _Toast(texto, tipo, self._ventana)
        # Un aviso que ya se desvaneció fue destruido (deleteLater): tocarlo lanza RuntimeError.
        self._vivos = [w for w in self._vivos if isValid(w) and not w.isHidden()]
        while len(self._vivos) >= MAXIMO_SIMULTANEOS:       # con mas no caben en la ventana
            self._vivos.pop(0)._desaparecer()
        # se apila hacia arriba desde la esquina inferior derecha; los que siguen vivos bajan a llenar huecos
        margen = 20
        y = self._ventana.height() - margen
        for otro in self._vivos:                            # el mas viejo queda abajo
            y -= otro.height()
            otro.deslizar_a(y)
            y -= 10
        y -= t.height()
        x = self._ventana.width() - margen - t.width()
        self._vivos.append(t)
        t.aparecer_en(x, y, ms)
