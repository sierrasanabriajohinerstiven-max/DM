"""La forma común de todas las pantallas.

Cada apartado abre con:
  - un TÍTULO grande ("Vender", "Fiado"…), con palabras de tienda; y
  - UNA FRASE que dice para qué sirve, para alguien que no sabe de tecnología.
(Plan §8.4.)

Y trae un botón "Actualizar" siempre a mano, por si algo se ve raro (plan §10).
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from interfaz.servicio_datos import ServicioDatos
from interfaz.widgets.baldosa import Baldosa


class PaginaBase(QWidget):
    #: Texto grande de la cabecera. Lo pone cada pantalla.
    titulo: str = ""
    #: Nombre del ícono de color de la cabecera (el mismo de la barra lateral). Lo pone cada pantalla.
    icono: str = ""
    #: La frase de "para qué sirve". La pone cada pantalla.
    proposito: str = ""
    #: Si es True, se refresca CADA vez que se abre (no solo la primera).
    #: Historial lo usa: ahí importa ver lo último.
    refresca_siempre: bool = False
    #: Si es True, el contenido va dentro de un área con scroll vertical (para
    #: pantallas de paneles apilados como Inicio; las de tabla no lo necesitan).
    contenido_con_scroll: bool = False

    def __init__(self, servicio: ServicioDatos, parent: QWidget | None = None):
        super().__init__(parent)
        self.servicio = servicio
        self._cargada_una_vez = False

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(34, 28, 34, 26)
        raiz.setSpacing(18)

        # ---- Cabecera ----
        cabecera = QHBoxLayout()
        cabecera.setSpacing(16)
        if self.icono:
            cabecera.addWidget(Baldosa(self.icono, 54), 0, Qt.AlignmentFlag.AlignTop)

        textos = QVBoxLayout()
        textos.setSpacing(2)
        lbl_titulo = QLabel(self.titulo)
        lbl_titulo.setObjectName("titulo")
        textos.addWidget(lbl_titulo)
        if self.proposito:
            lbl_prop = QLabel(self.proposito)
            lbl_prop.setObjectName("subtitulo")
            lbl_prop.setWordWrap(True)
            textos.addWidget(lbl_prop)
        cabecera.addLayout(textos, 1)

        self.btn_actualizar = QPushButton("Actualizar")
        self.btn_actualizar.setObjectName("enlace")
        self.btn_actualizar.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_actualizar.clicked.connect(self.refrescar)
        cabecera.addWidget(self.btn_actualizar, 0, Qt.AlignmentFlag.AlignTop)

        raiz.addLayout(cabecera)


        # ---- Contenido (lo llena cada pantalla) ----
        self.contenido = QVBoxLayout()
        self.contenido.setSpacing(12)
        if self.contenido_con_scroll:
            interior = QWidget()
            interior.setLayout(self.contenido)
            area = QScrollArea()
            area.setWidgetResizable(True)
            area.setFrameShape(QFrame.Shape.NoFrame)
            area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            area.setWidget(interior)
            raiz.addWidget(area, 1)
        else:
            raiz.addLayout(self.contenido, 1)

    # ------------------------------------------------------------------ ciclo

    def al_entrar(self) -> None:
        """La ventana principal lo llama cada vez que se muestra esta página.

        La primera vez fuerza una carga; las siguientes solo refrescan si la
        pantalla lo pide (Historial sí, Inventario no — vive de la caché)."""
        if self.refresca_siempre or not self._cargada_una_vez:
            self._cargada_una_vez = True
            self.refrescar()

    def refrescar(self) -> None:
        """Vuelve a pedir los datos. Cada pantalla lo implementa."""

    def accion_nueva(self) -> None:
        """Atajo Ctrl+N. Las pantallas con un botón "Nuevo…" (Inventario,
        Clientes) lo enganchan aquí; las demás lo dejan en blanco."""

    # --------------------------------------------------------------- utilidades

    def agregar(self, widget: QWidget, estirar: int = 0) -> None:
        self.contenido.addWidget(widget, estirar)
