"""La baldosa de color: el ícono de un apartado o de un tema, dentro de un cuadrado redondeado.

La misma de la barra lateral, para repetirla en cabeceras, tarjetas, diálogos y avisos.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel

from interfaz import iconos


class Baldosa(QLabel):
    def __init__(self, nombre: str, tam: int = 44):
        super().__init__()
        self.nombre = nombre
        self.setFixedSize(tam, tam)
        self.setPixmap(iconos.baldosa_pixmap(nombre, tam))
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet("background: transparent; border: none;")


def fila_titulo(icono: str, texto: str, tam: int = 30, nombre: str = "seccionTitulo", estilo: str = "") -> QHBoxLayout:
    """El título de una tarjeta, con su baldosa de color al lado."""
    fila = QHBoxLayout()
    fila.setSpacing(10)
    fila.addWidget(Baldosa(icono, tam))
    titulo = QLabel(texto)
    titulo.setObjectName(nombre)
    if estilo:
        titulo.setStyleSheet(estilo)
    fila.addWidget(titulo)
    fila.addStretch(1)
    return fila
