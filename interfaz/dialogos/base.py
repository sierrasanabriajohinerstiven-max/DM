"""Base para los diálogos que piden datos en segundo plano.

Un `servicio.ejecutar(..., al_terminar=cb)` puede devolver el resultado DESPUÉS
de que el usuario haya cerrado el diálogo. Si `cb` toca un widget del diálogo ya
destruido, la app se cae. `DialogoBase.seguro(cb)` envuelve el callback para que
no haga nada si el diálogo ya se cerró.
"""

from __future__ import annotations

from typing import Callable

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QWidget


def botonera(
    aceptar: str = "Guardar",
    *,
    cancelar: str | None = "Cancelar",
    primario: bool = True,
) -> QDialogButtonBox:
    """QDialogButtonBox con los textos en español ya puestos. Conecta
    `accepted`/`rejected` en quien la use."""
    flags = QDialogButtonBox.StandardButton.Ok
    if cancelar is not None:
        flags |= QDialogButtonBox.StandardButton.Cancel
    caja = QDialogButtonBox(flags)
    ok = caja.button(QDialogButtonBox.StandardButton.Ok)
    ok.setText(aceptar)
    if primario:
        ok.setObjectName("primario")
    if cancelar is not None:
        caja.button(QDialogButtonBox.StandardButton.Cancel).setText(cancelar)
    return caja


def botonera_cerrar(texto: str = "Cerrar") -> QDialogButtonBox:
    caja = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
    caja.button(QDialogButtonBox.StandardButton.Close).setText(texto)
    return caja


class DialogoBase(QDialog):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._cerrado = False
        self.finished.connect(lambda _=0: setattr(self, "_cerrado", True))

    def seguro(self, cb: Callable) -> Callable:
        def envuelto(*a, **k):
            if not self._cerrado:
                return cb(*a, **k)
        return envuelto
