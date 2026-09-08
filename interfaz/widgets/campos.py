"""Campos de entrada a medida."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QValidator
from PySide6.QtWidgets import QSpinBox


class SpinPesos(QSpinBox):
    """Un campo de dinero: siempre con "$ " y el punto de miles ("$ 2.500").

    `QSpinBox.setGroupSeparatorShown` de Qt no agrupa los números de 4 cifras
    ("8500" en vez de "8.500"), así que se formatea a mano.
    """

    def __init__(self, maximo: int = 99_999_999, paso: int = 50, parent=None):
        super().__init__(parent)
        self.setRange(0, maximo)
        self.setSingleStep(paso)
        self.setPrefix("$ ")
        self.setAlignment(Qt.AlignmentFlag.AlignRight)

    def textFromValue(self, valor: int) -> str:  # noqa: N802 (API de Qt)
        return f"{valor:,}".replace(",", ".")

    def valueFromText(self, texto: str) -> int:  # noqa: N802
        digitos = "".join(c for c in texto if c.isdigit())
        return int(digitos or 0)

    def validate(self, texto: str, pos: int):  # noqa: N802
        limpio = texto.replace(self.prefix(), "")
        if limpio == "" or all(c.isdigit() or c == "." for c in limpio):
            return QValidator.State.Acceptable, texto, pos
        return QValidator.State.Invalid, texto, pos
