"""Campos de entrada a medida."""

from __future__ import annotations

from PySide6.QtCore import QDate, Qt
from PySide6.QtGui import QValidator
from PySide6.QtWidgets import QCalendarWidget, QDateEdit, QSpinBox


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


class FechaEdit(QDateEdit):
    """QDateEdit con el calendario emergente ya configurado y con tamaño
    decente (el popup por defecto de Qt sale apretado y con las semanas
    cortadas cuando lleva estilos propios)."""

    def __init__(self, fecha: QDate | None = None, parent=None):
        super().__init__(parent)
        self.setDisplayFormat("dd/MM/yyyy")
        self.setCalendarPopup(True)
        self.setDate(fecha or QDate.currentDate())

        cal = QCalendarWidget(self)
        cal.setGridVisible(True)
        cal.setVerticalHeaderFormat(QCalendarWidget.VerticalHeaderFormat.NoVerticalHeader)
        cal.setHorizontalHeaderFormat(
            QCalendarWidget.HorizontalHeaderFormat.SingleLetterDayNames)
        cal.setFirstDayOfWeek(Qt.DayOfWeek.Monday)
        cal.setMinimumSize(320, 270)
        self.setCalendarWidget(cal)
