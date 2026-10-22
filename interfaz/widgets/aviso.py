"""Avisos flotantes (toasts): mensajes cortos que aparecen abajo a la derecha,
confirman una acción y se van solos.

Uso:  self.window().avisar("Producto guardado")            # éxito
      self.window().avisar("No se pudo borrar", "error")
"""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPoint, QPropertyAnimation, QTimer
from PySide6.QtWidgets import QLabel, QGraphicsOpacityEffect, QWidget
from shiboken6 import isValid

from interfaz import tema

_COLORES = {
    "ok": (tema.EXITO_FONDO, tema.EXITO),
    "info": (tema.SUPERFICIE_2, tema.TEXTO),
    "aviso": (tema.ADVERTENCIA_FONDO, tema.ADVERTENCIA),
    "error": (tema.PELIGRO_FONDO, tema.PELIGRO),
}


MAXIMO_SIMULTANEOS = 3


class _Toast(QLabel):
    def __init__(self, texto: str, tipo: str, parent: QWidget):
        super().__init__(texto, parent)
        fondo, color = _COLORES.get(tipo, _COLORES["info"])
        self.setStyleSheet(
            f"background: {fondo}; color: {color}; border: 1px solid {color};"
            f"border-radius: 10px; padding: 12px 16px; font-weight: 600;")
        self.setWordWrap(True)
        self.setMaximumWidth(360)
        self.adjustSize()
        self._efecto = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._efecto)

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
