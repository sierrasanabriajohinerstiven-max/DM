"""La barra lateral: cómo se mueve uno entre apartados.

Seis entradas principales con ICONO + TEXTO siempre visible. Abajo, lo que se
usa poco: Historial y Configuración.  (Plan §8.2.)

No hay "cerrar sesión": la app es de uso propio y no tiene login.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, QSize, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from interfaz import iconos, tema
from interfaz.widgets.campana import Campana

APARTADOS = [
    ("inicio", "Inicio"),
    ("vender", "Vender"),
    ("inventario", "Inventario"),
    ("clientes", "Clientes"),
    ("fiado", "Fiado"),
    ("facturas", "Facturas"),
]

APARTADOS_PIE = [
    ("caja", "Caja"),
    ("pedidos", "Pedidos"),
    ("historial", "Historial"),
    ("configuracion", "Configuración"),
]


class BarraLateral(QWidget):
    #: se emite con el id del apartado ("inicio", "vender"…)
    navego = Signal(str)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("barraLateral")
        self.setFixedWidth(216)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)

        caja = QVBoxLayout(self)
        caja.setContentsMargins(0, 20, 0, 14)
        caja.setSpacing(2)

        marca = QLabel("DM")
        marca.setObjectName("marca")
        marca.setAlignment(Qt.AlignmentFlag.AlignCenter)
        caja.addWidget(marca)
        caja.addSpacing(14)

        self.campana = Campana()
        self.campana.ir_a.connect(self.navego)
        caja.addWidget(self.campana)
        caja.addSpacing(10)

        self._grupo = QButtonGroup(self)
        self._grupo.setExclusive(True)
        self._botones: dict[str, QPushButton] = {}

        for id_apartado, texto in APARTADOS:
            self._agregar_boton(caja, id_apartado, texto)

        caja.addStretch(1)

        sep = QLabel("MÁS")
        sep.setContentsMargins(20, 0, 0, 4)
        sep.setStyleSheet(f"color: {tema.LATERAL_TEXTO_TENUE}; font-size: 9pt; letter-spacing: 1px;")
        caja.addWidget(sep)
        for id_apartado, texto in APARTADOS_PIE:
            self._agregar_boton(caja, id_apartado, texto)

    def _agregar_boton(self, caja: QVBoxLayout, id_apartado: str, texto: str) -> None:
        btn = QPushButton(f"  {texto}")
        btn.setObjectName("navItem")
        btn.setCheckable(True)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setIcon(iconos.icono(id_apartado, tema.LATERAL_TEXTO))
        btn.setIconSize(QSize(20, 20))
        btn.clicked.connect(lambda _=False, i=id_apartado: self.navego.emit(i))
        self._grupo.addButton(btn)
        self._botones[id_apartado] = btn
        caja.addWidget(btn)

    def marcar(self, id_apartado: str) -> None:
        """Deja marcado el apartado activo sin re-emitir la señal."""
        for iid, btn in self._botones.items():
            activo = iid == id_apartado
            btn.setChecked(activo)
            btn.setIcon(iconos.icono(
                iid, tema.LATERAL_TEXTO_ACTIVO if activo else tema.LATERAL_TEXTO))
