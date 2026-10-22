"""Base para los diálogos que piden datos en segundo plano.

Un `servicio.ejecutar(..., al_terminar=cb)` puede devolver el resultado DESPUÉS
de que el usuario haya cerrado el diálogo. Si `cb` toca un widget del diálogo ya
destruido, la app se cae. `DialogoBase.seguro(cb)` envuelve el callback para que
no haga nada si el diálogo ya se cerró.
"""

from __future__ import annotations

from typing import Callable

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)


def franja_titulo(icono: str, titulo: str, con_margen: bool = False) -> QWidget:
    """La franja de arriba de un diálogo: la baldosa de color de su apartado y el título."""
    from PySide6.QtWidgets import QHBoxLayout

    from interfaz.widgets.baldosa import Baldosa

    franja = QWidget()
    fila = QHBoxLayout(franja)
    fila.setContentsMargins(22, 18, 22, 6) if con_margen else fila.setContentsMargins(0, 0, 0, 6)
    fila.setSpacing(12)
    fila.addWidget(Baldosa(icono, 42))
    t = QLabel(titulo)
    t.setObjectName("seccionTitulo")
    t.setStyleSheet("font-size: 14pt; font-weight: 700;")
    fila.addWidget(t, 1)
    return franja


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
    # Enter = aceptar (guardar / registrar / cobrar). Los campos de varias
    # líneas (QPlainTextEdit) se quedan el Enter, así que no interfiere.
    ok.setDefault(True)
    ok.setAutoDefault(True)
    if primario:
        ok.setObjectName("primario")
    if cancelar is not None:
        cancel = caja.button(QDialogButtonBox.StandardButton.Cancel)
        cancel.setText(cancelar)
        cancel.setAutoDefault(False)
    return caja


def botonera_cerrar(texto: str = "Cerrar") -> QDialogButtonBox:
    caja = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
    caja.button(QDialogButtonBox.StandardButton.Close).setText(texto)
    return caja


class _ConfirmarEscribiendo(QDialog):
    def __init__(self, titulo: str, mensaje: str, palabra: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(titulo)
        self.setMinimumWidth(460)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 16)
        lay.setSpacing(12)

        m = QLabel(mensaje)
        m.setWordWrap(True)
        lay.addWidget(m)

        pedir = QLabel(f'Para confirmar, escribe <b>{palabra}</b> aquí abajo:')
        pedir.setWordWrap(True)
        lay.addWidget(pedir)

        self._campo = QLineEdit()
        self._campo.textChanged.connect(self._revisar)
        lay.addWidget(self._campo)

        self._botones = botonera("Confirmar", primario=False)
        self._ok = self._botones.button(QDialogButtonBox.StandardButton.Ok)
        self._ok.setObjectName("peligro")
        self._ok.setEnabled(False)
        self._botones.accepted.connect(self.accept)
        self._botones.rejected.connect(self.reject)
        lay.addWidget(self._botones)
        self._palabra = palabra

    def _revisar(self, texto: str) -> None:
        self._ok.setEnabled(texto.strip().upper() == self._palabra.upper())


def confirmar_escribiendo(parent, titulo: str, mensaje: str, palabra: str) -> bool:
    """Confirmación fuerte: el usuario tiene que escribir `palabra` exactamente.
    Para las acciones que no se pueden deshacer."""
    return _ConfirmarEscribiendo(titulo, mensaje, palabra, parent).exec() == QDialog.DialogCode.Accepted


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
