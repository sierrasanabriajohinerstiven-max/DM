"""La campana de avisos de la barra lateral.

Muestra un número si hay algo que necesita atención (fiados vencidos, productos
por acabarse…). Al tocarla, abre un panel con la lista; cada aviso lleva a su
apartado.
"""

from __future__ import annotations

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from interfaz import iconos, tema


class _Panel(QFrame):
    """El desplegable con la lista de avisos."""

    ir_a = Signal(str)

    def __init__(self, parent: QWidget):
        super().__init__(parent, Qt.WindowType.Popup)
        self.setObjectName("panelAvisos")
        self.setFixedWidth(340)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        lay.setSpacing(0)

        cab = QLabel("Avisos")
        cab.setStyleSheet("font-weight: 700; padding: 8px 10px 6px;")
        lay.addWidget(cab)

        self._area = QScrollArea()
        self._area.setWidgetResizable(True)
        self._area.setFrameShape(QScrollArea.Shape.NoFrame)
        self._area.setMaximumHeight(360)
        self._cont = QWidget()
        self._lista = QVBoxLayout(self._cont)
        self._lista.setContentsMargins(6, 0, 6, 6)
        self._lista.setSpacing(6)
        self._lista.addStretch(1)
        self._area.setWidget(self._cont)
        lay.addWidget(self._area)

    def pintar(self, avisos: list[dict]) -> None:
        while self._lista.count() > 1:
            it = self._lista.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

        if not avisos:
            vacio = QLabel("Todo en orden. Nada que necesite tu atención.")
            vacio.setObjectName("ayuda")
            vacio.setWordWrap(True)
            vacio.setContentsMargins(8, 8, 8, 12)
            self._lista.insertWidget(0, vacio)
            return

        for a in avisos:
            self._lista.insertWidget(self._lista.count() - 1, self._tarjeta(a))

    def _tarjeta(self, a: dict) -> QWidget:
        w = QFrame()
        w.setObjectName("avisoItem")
        col = {"peligro": tema.PELIGRO, "aviso": tema.ADVERTENCIA}.get(a["tipo"], tema.TEXTO_SUAVE)
        v = QVBoxLayout(w)
        v.setContentsMargins(12, 10, 12, 10)
        v.setSpacing(6)
        punto = QLabel("●  " + a["texto"])
        punto.setWordWrap(True)
        punto.setStyleSheet(f"color: {tema.TEXTO};")
        v.addWidget(punto)
        b = QPushButton(a["accion"])
        b.setObjectName("enlace")
        b.clicked.connect(lambda: (self.ir_a.emit(a["ir_a"]), self.close()))
        v.addWidget(b, 0, Qt.AlignmentFlag.AlignLeft)
        w.setStyleSheet(f"QFrame#avisoItem {{ border-left: 3px solid {col}; "
                        f"background: {tema.SUPERFICIE_2}; border-radius: 6px; }}")
        return w


class Campana(QWidget):
    ir_a = Signal(str)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._avisos: list[dict] = []

        fila = QHBoxLayout(self)
        fila.setContentsMargins(0, 0, 12, 0)             # el botón ya trae su margen: queda alineado con las demás filas
        fila.setSpacing(8)

        self._btn = QPushButton("  Avisos")
        self._btn.setObjectName("navItem")
        self._btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn.setIcon(iconos.baldosa("campana"))
        from PySide6.QtCore import QSize
        self._btn.setIconSize(QSize(28, 28))
        self._btn.clicked.connect(self._abrir)
        fila.addWidget(self._btn, 1)

        self._badge = QLabel("")
        self._badge.setObjectName("badge")
        self._badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._badge.setFixedSize(22, 22)
        self._badge.hide()
        fila.addWidget(self._badge)

        self._panel = _Panel(self)
        self._panel.ir_a.connect(self.ir_a)

    def actualizar(self, avisos: list[dict]) -> None:
        self._avisos = avisos or []
        n = len(self._avisos)
        self._badge.setText(str(n) if n < 100 else "99+")
        self._badge.setVisible(n > 0)
        hay_grave = any(a["tipo"] == "peligro" for a in self._avisos)
        self._badge.setProperty("grave", hay_grave)
        self._badge.style().unpolish(self._badge)
        self._badge.style().polish(self._badge)
        self._panel.pintar(self._avisos)

    def _abrir(self) -> None:
        g = self._btn.mapToGlobal(QPoint(self._btn.width() - 6, self._btn.height() + 2))
        self._panel.move(g)
        self._panel.show()
