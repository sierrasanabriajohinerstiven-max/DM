"""La barra lateral: cómo se mueve uno entre apartados.

Cinco entradas con ICONO + TEXTO siempre visible (en la vieja el texto estaba
colapsado y había que adivinar los iconos). Abajo, lo que se usa poco:
Facturas, Historial, Configuración.  (Plan §8.2.)

No hay "cerrar sesión": la app es de uso propio y no tiene login.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from interfaz import tema

# id interno  ->  (texto que se ve, icono)
# El icono es un emoji por ahora: se cambia por el del logo cuando esté.
APARTADOS = [
    ("inicio", "Inicio", "🏠"),
    ("vender", "Vender", "🛒"),
    ("inventario", "Inventario", "📦"),
    ("clientes", "Clientes", "👥"),
    ("fiado", "Fiado", "📓"),
]

APARTADOS_PERFIL = [
    ("facturas", "Facturas", "🧾"),
    ("historial", "Historial", "🕘"),
    ("configuracion", "Configuración", "⚙️"),
]


class BarraLateral(QWidget):
    #: se emite con el id del apartado ("inicio", "vender"…)
    navego = Signal(str)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("barraLateral")
        self.setFixedWidth(210)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)

        caja = QVBoxLayout(self)
        caja.setContentsMargins(0, 18, 0, 14)
        caja.setSpacing(2)

        marca = QLabel("STITH")
        marca.setObjectName("marca")
        marca.setAlignment(Qt.AlignmentFlag.AlignCenter)
        caja.addWidget(marca)
        caja.addSpacing(18)

        self._grupo = QButtonGroup(self)
        self._grupo.setExclusive(True)
        self._botones: dict[str, QPushButton] = {}

        for id_apartado, texto, icono in APARTADOS:
            self._agregar_boton(caja, id_apartado, texto, icono)

        caja.addStretch(1)

        sep = QLabel("MÁS")
        sep.setContentsMargins(18, 0, 0, 4)
        sep.setStyleSheet(f"color: {tema.LATERAL_TEXTO_TENUE}; font-size: 9pt; letter-spacing: 1px;")
        caja.addWidget(sep)
        for id_apartado, texto, icono in APARTADOS_PERFIL:
            self._agregar_boton(caja, id_apartado, texto, icono)

    def _agregar_boton(self, caja: QVBoxLayout, id_apartado: str, texto: str, icono: str) -> None:
        btn = QPushButton(f"{icono}   {texto}")
        btn.setObjectName("navItem")
        btn.setCheckable(True)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.clicked.connect(lambda _=False, i=id_apartado: self.navego.emit(i))
        self._grupo.addButton(btn)
        self._botones[id_apartado] = btn
        caja.addWidget(btn)

    def marcar(self, id_apartado: str) -> None:
        """Deja marcado el apartado activo sin re-emitir la señal."""
        btn = self._botones.get(id_apartado)
        if btn is not None:
            btn.setChecked(True)
