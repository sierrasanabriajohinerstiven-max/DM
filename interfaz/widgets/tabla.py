"""Tabla de solo lectura sobre una lista de diccionarios.

La usan Inventario, Clientes, Facturas, Historial: todas muestran una lista que
se filtra en memoria y de la que se elige una fila. Cada pantalla solo define
sus columnas y le pasa las filas ya cargadas.
"""

from __future__ import annotations

from typing import Any, Callable

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHeaderView,
    QLabel,
    QLineEdit,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from interfaz.util import ordenar_por_busqueda


class Columna:
    def __init__(
        self,
        titulo: str,
        clave: str,
        *,
        formato: Callable[[Any], str] | None = None,
        alinear_derecha: bool = False,
        ancho: int | None = None,
        estirar: bool = False,
        color: Callable[[dict], str | None] | None = None,
    ):
        self.titulo = titulo
        self.clave = clave
        self.formato = formato or (lambda v: "" if v is None else str(v))
        self.alinear_derecha = alinear_derecha
        self.ancho = ancho
        self.estirar = estirar
        self.color = color


class _Modelo(QAbstractTableModel):
    def __init__(self, columnas: list[Columna]):
        super().__init__()
        self._cols = columnas
        self._filas: list[dict] = []

    def poner(self, filas: list[dict]) -> None:
        self.beginResetModel()
        self._filas = filas
        self.endResetModel()

    def fila(self, r: int) -> dict | None:
        return self._filas[r] if 0 <= r < len(self._filas) else None

    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._filas)

    def columnCount(self, parent=QModelIndex()) -> int:
        return len(self._cols)

    def headerData(self, sec, orient, role=Qt.ItemDataRole.DisplayRole):
        if orient != Qt.Orientation.Horizontal:
            return None
        if role == Qt.ItemDataRole.DisplayRole:
            return self._cols[sec].titulo
        if role == Qt.ItemDataRole.TextAlignmentRole:
            der = self._cols[sec].alinear_derecha
            return int((Qt.AlignmentFlag.AlignRight if der else Qt.AlignmentFlag.AlignLeft)
                       | Qt.AlignmentFlag.AlignVCenter)
        return None

    def data(self, index: QModelIndex, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        col = self._cols[index.column()]
        fila = self._filas[index.row()]
        if role == Qt.ItemDataRole.DisplayRole:
            return col.formato(fila.get(col.clave))
        if role == Qt.ItemDataRole.TextAlignmentRole and col.alinear_derecha:
            return int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        if role == Qt.ItemDataRole.ForegroundRole and col.color is not None:
            c = col.color(fila)
            if c:
                return QColor(c)
        return None


class TablaLista(QWidget):
    """Campo de búsqueda + tabla. Emite `elegida(dict)` al hacer doble clic o
    Enter en una fila, y `seleccion(dict | None)` al cambiar la fila activa."""

    elegida = Signal(dict)
    seleccion = Signal(object)

    def __init__(
        self,
        columnas: list[Columna],
        *,
        placeholder: str = "Buscar…",
        buscar_en: tuple[str, str] = ("codigo", "nombre"),
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self._cols = columnas
        self._clave_codigo, self._clave_nombre = buscar_en
        self._todo: list[dict] = []

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        self.busqueda = QLineEdit()
        self.busqueda.setPlaceholderText(placeholder)
        self.busqueda.setClearButtonEnabled(True)
        self.busqueda.textChanged.connect(lambda _: self._filtrar())
        lay.addWidget(self.busqueda)

        self._modelo = _Modelo(columnas)
        self.tabla = QTableView()
        self.tabla.setModel(self._modelo)
        self.tabla.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabla.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla.setAlternatingRowColors(True)
        self.tabla.setShowGrid(False)
        self.tabla.verticalHeader().setVisible(False)
        self.tabla.verticalHeader().setDefaultSectionSize(38)
        self.tabla.doubleClicked.connect(self._doble_clic)
        self.tabla.activated.connect(self._doble_clic)
        self.tabla.selectionModel().currentRowChanged.connect(self._cambio_fila)

        cab = self.tabla.horizontalHeader()
        cab.setHighlightSections(False)
        for i, col in enumerate(columnas):
            if col.estirar:
                cab.setSectionResizeMode(i, QHeaderView.ResizeMode.Stretch)
            elif col.ancho:
                cab.setSectionResizeMode(i, QHeaderView.ResizeMode.Fixed)
                self.tabla.setColumnWidth(i, col.ancho)
            else:
                cab.setSectionResizeMode(i, QHeaderView.ResizeMode.ResizeToContents)
        lay.addWidget(self.tabla, 1)

        self._contador = QLabel("")
        self._contador.setObjectName("ayuda")
        lay.addWidget(self._contador)

    # ------------------------------------------------------------------

    def cargar(self, filas: list[dict]) -> None:
        self._todo = filas
        self._filtrar()

    def _filtrar(self) -> None:
        texto = self.busqueda.text()
        filas = ordenar_por_busqueda(
            texto, self._todo,
            codigo=lambda f: str(f.get(self._clave_codigo, "")),
            nombre=lambda f: str(f.get(self._clave_nombre, "")),
        )
        self._modelo.poner(filas)
        total = len(self._todo)
        self._contador.setText(
            f"{len(filas)} de {total}" if texto else f"{total} en total"
        )
        self.seleccion.emit(None)

    def fila_activa(self) -> dict | None:
        idx = self.tabla.currentIndex()
        return self._modelo.fila(idx.row()) if idx.isValid() else None

    def _doble_clic(self, index: QModelIndex) -> None:
        fila = self._modelo.fila(index.row())
        if fila is not None:
            self.elegida.emit(fila)

    def _cambio_fila(self, actual: QModelIndex, _previo: QModelIndex) -> None:
        self.seleccion.emit(self._modelo.fila(actual.row()) if actual.isValid() else None)
