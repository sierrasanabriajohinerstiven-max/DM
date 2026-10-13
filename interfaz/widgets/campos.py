"""Campos de entrada a medida."""

from __future__ import annotations

from PySide6.QtCore import QDate, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPalette, QPen, QPixmap, QPolygonF, QValidator
from PySide6.QtWidgets import (
    QCalendarWidget,
    QDateEdit,
    QSpinBox,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTableView,
    QToolButton,
)

from interfaz import tema


def _icono_chevron(hacia_derecha: bool, color: str, tam: int = 16) -> QIcon:
    """Flecha fina tipo iOS (‹ ›), para reemplazar el triángulo por defecto
    de Qt en los botones de mes anterior/siguiente del calendario."""
    pix = QPixmap(tam, tam)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    pluma = QPen(QColor(color))
    pluma.setWidthF(tam * 0.13)
    pluma.setCapStyle(Qt.PenCapStyle.RoundCap)
    pluma.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pluma)
    cx, cy, r = tam / 2, tam / 2, tam * 0.22
    dx = r if hacia_derecha else -r
    puntos = QPolygonF([
        QPointF(cx - dx, cy - r), QPointF(cx + dx, cy), QPointF(cx - dx, cy + r),
    ])
    p.drawPolyline(puntos)
    p.end()
    return QIcon(pix)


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


class _DelegadoDiaCalendario(QStyledItemDelegate):
    """Pinta el día de hoy y el elegido como un círculo azul relleno, en vez
    del rectángulo cuadrado que dibuja Qt por defecto (look más moderno,
    estilo Google Calendar/Material)."""

    def __init__(self, calendario: QCalendarWidget) -> None:
        super().__init__(calendario)
        self._cal = calendario

    def _fecha_de(self, indice) -> QDate:
        primero = QDate(self._cal.yearShown(), self._cal.monthShown(), 1)
        offset = (primero.dayOfWeek() - self._cal.firstDayOfWeek().value + 7) % 7
        return primero.addDays(indice.row() * 7 + indice.column() - offset)

    def paint(self, painter: QPainter, opcion, indice) -> None:  # noqa: N802
        fecha = self._fecha_de(indice)
        seleccionado = fecha == self._cal.selectedDate()
        hoy = fecha == QDate.currentDate()
        hover = bool(opcion.state & QStyle.StateFlag.State_MouseOver)

        opcion = QStyleOptionViewItem(opcion)
        opcion.state &= ~(
            QStyle.StateFlag.State_Selected
            | QStyle.StateFlag.State_MouseOver
            | QStyle.StateFlag.State_HasFocus
        )

        if seleccionado or hoy or hover:
            painter.save()
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            lado = min(opcion.rect.width(), opcion.rect.height()) * 0.72
            circulo = QRectF(0, 0, lado, lado)
            circulo.moveCenter(QPointF(opcion.rect.center()))
            if seleccionado:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(tema.MARCA))
            elif hoy:
                painter.setPen(QPen(QColor(tema.MARCA), 1.4))
                painter.setBrush(Qt.BrushStyle.NoBrush)
            else:  # solo hover, ni hoy ni elegido: un toque sutil bajo el cursor
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(tema.SUPERFICIE_2))
            painter.drawEllipse(circulo)
            painter.restore()
            if seleccionado:
                opcion.palette.setColor(QPalette.ColorRole.Text, QColor("#FFFFFF"))

        super().paint(painter, opcion, indice)


class FechaEdit(QDateEdit):
    """QDateEdit con el calendario emergente ya configurado y con tamaño
    decente (el popup por defecto de Qt sale apretado y con las semanas
    cortadas cuando lleva estilos propios)."""

    def __init__(self, fecha: QDate | None = None, parent=None):
        super().__init__(parent)
        self.setDisplayFormat("dd/MM/yyyy")
        self.setCalendarPopup(True)
        self.setDate(fecha or QDate.currentDate())
        # Ancho mínimo a mano: el sizeHint de QDateEdit no siempre reserva bien
        # el espacio del botón de calendario cuando se le toca el padding por
        # QSS, y la fecha completa terminaba cortada.
        self.setMinimumWidth(128)

        cal = QCalendarWidget(self)
        cal.setGridVisible(False)
        cal.setVerticalHeaderFormat(QCalendarWidget.VerticalHeaderFormat.NoVerticalHeader)
        cal.setHorizontalHeaderFormat(
            QCalendarWidget.HorizontalHeaderFormat.SingleLetterDayNames)
        cal.setFirstDayOfWeek(Qt.DayOfWeek.Monday)
        cal.setMinimumSize(320, 270)
        tabla = cal.findChild(QTableView)
        if tabla is not None:
            tabla.setItemDelegate(_DelegadoDiaCalendario(cal))

        # Los triángulos de mes anterior/siguiente que trae Qt por defecto se
        # ven anticuados (y a veces salen con un color raro, ajeno al tema).
        # Se reemplazan por chevrones finos dibujados a mano.
        btn_prev = cal.findChild(QToolButton, "qt_calendar_prevmonth")
        btn_sig = cal.findChild(QToolButton, "qt_calendar_nextmonth")
        if btn_prev is not None:
            btn_prev.setText("")
            btn_prev.setIcon(_icono_chevron(False, tema.TEXTO))
        if btn_sig is not None:
            btn_sig.setText("")
            btn_sig.setIcon(_icono_chevron(True, tema.TEXTO))

        self.setCalendarWidget(cal)
