"""Barra de acciones para la fila elegida de una lista.

Aparece SOLO cuando hay una fila seleccionada, y muestra su nombre para que
quede claro sobre qué se va a actuar. Las mismas acciones se ofrecen también en
el clic derecho de la tabla (TablaLista.con_acciones).
"""

from __future__ import annotations

from typing import Callable

from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton

Accion = tuple[str, Callable[[dict], None]]


class BarraAcciones(QFrame):
    def __init__(
        self,
        acciones: list[Accion],
        *,
        etiqueta: Callable[[dict], str] = lambda f: str(f.get("nombre", "")),
        parent=None,
    ):
        super().__init__(parent)
        self._acciones = acciones
        self._etiqueta = etiqueta
        self._fila: dict | None = None
        self.setObjectName("barraAcciones")

        fila = QHBoxLayout(self)
        fila.setContentsMargins(14, 8, 14, 8)
        fila.setSpacing(8)

        self._nombre = QLabel("")
        self._nombre.setStyleSheet("font-weight: 600;")
        fila.addWidget(self._nombre)
        fila.addStretch(1)

        for texto, fn in acciones:
            b = QPushButton(texto)
            if texto.lower().startswith(("borrar", "eliminar")):
                b.setObjectName("peligro")
            b.clicked.connect(lambda _=False, g=fn: g(self._fila) if self._fila else None)
            fila.addWidget(b)

        self.hide()

    def mostrar_para(self, fila: dict | None) -> None:
        self._fila = fila
        if fila is None:
            self.hide()
            return
        self._nombre.setText("▸  " + self._etiqueta(fila))
        self.show()

    def acciones(self) -> list[Accion]:
        return self._acciones
