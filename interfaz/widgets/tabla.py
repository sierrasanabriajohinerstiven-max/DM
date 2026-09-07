"""Tabla de solo lectura sobre una lista de diccionarios.

La usan Inventario, Clientes, Fiado, Facturas, Historial, Configuración. Cada
pantalla define sus columnas y le pasa las filas ya cargadas. La tabla se
encarga de: buscar, ordenar al hacer clic en una cabecera, el menú de clic
derecho, el estado vacío y el contador de abajo.
"""

from __future__ import annotations

from typing import Any, Callable

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QSettings, Qt, Signal
from PySide6.QtGui import QAction, QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMenu,
    QStackedLayout,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from interfaz import iconos, tema
from interfaz.util import normalizar_texto, ordenar_por_busqueda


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
        orden: Callable[[dict], Any] | None = None,
    ):
        self.titulo = titulo
        self.clave = clave
        self.formato = formato or (lambda v: "" if v is None else str(v))
        self.alinear_derecha = alinear_derecha
        self.ancho = ancho
        self.estirar = estirar
        self.color = color
        #: cómo ordenar por esta columna (por defecto, por el valor de la clave)
        self.orden = orden or (lambda f: f.get(clave))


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
        vacio: str = "No hay nada para mostrar.",
        id_tabla: str | None = None,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self._cols = columnas
        self._clave_codigo, self._clave_nombre = buscar_en
        #: si se da, la app recuerda entre sesiones el ancho de las columnas
        self._id_tabla = id_tabla
        self._todo: list[dict] = []
        self._orden_col: int | None = None
        self._orden_desc = False
        self._acciones: list[tuple[str, Callable[[dict], None]]] = []
        self._resumen_pie: Callable[[list[dict]], str] | None = None

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        # --- búsqueda con lupa ---
        self.busqueda = QLineEdit()
        self.busqueda.setPlaceholderText(placeholder)
        self.busqueda.setClearButtonEnabled(True)
        self.busqueda.addAction(iconos.icono("buscar", tema.TEXTO_TENUE, 18),
                                QLineEdit.ActionPosition.LeadingPosition)
        self.busqueda.textChanged.connect(lambda _: self._render())
        lay.addWidget(self.busqueda)

        # --- tabla y estado vacío, apilados ---
        self._pila = QStackedLayout()
        self._modelo = _Modelo(columnas)
        self.tabla = QTableView()
        self.tabla.setModel(self._modelo)
        self.tabla.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabla.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla.setShowGrid(False)
        self.tabla.setWordWrap(False)
        self.tabla.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tabla.customContextMenuRequested.connect(self._menu_contextual)
        self.tabla.verticalHeader().setVisible(False)
        self.tabla.verticalHeader().setDefaultSectionSize(40)
        self.tabla.doubleClicked.connect(self._doble_clic)
        self.tabla.activated.connect(self._doble_clic)
        self.tabla.selectionModel().currentRowChanged.connect(self._cambio_fila)

        cab = self.tabla.horizontalHeader()
        cab.setHighlightSections(False)
        cab.setSectionsClickable(True)
        cab.sectionClicked.connect(self._ordenar_por)
        self._cols_interactivas: list[int] = []
        for i, col in enumerate(columnas):
            if col.estirar:
                cab.setSectionResizeMode(i, QHeaderView.ResizeMode.Stretch)
            elif col.ancho:
                cab.setSectionResizeMode(i, QHeaderView.ResizeMode.Interactive)
                self.tabla.setColumnWidth(i, col.ancho)
                self._cols_interactivas.append(i)
            else:
                cab.setSectionResizeMode(i, QHeaderView.ResizeMode.ResizeToContents)
        self._restaurar_anchos()
        cab.sectionResized.connect(self._guardar_ancho)
        self._pila.addWidget(self.tabla)

        self._vacio = QLabel(vacio)
        self._vacio.setObjectName("ayuda")
        self._vacio.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._vacio.setWordWrap(True)
        self._pila.addWidget(self._vacio)

        cont = QWidget()
        cont.setLayout(self._pila)
        lay.addWidget(cont, 1)

        pie = QLabel("")
        pie.setObjectName("ayuda")
        self.contador = pie
        lay.addWidget(pie)

    # ------------------------------------------------------------------ config

    def con_acciones(self, acciones: list[tuple[str, Callable[[dict], None]]]) -> None:
        """Menú de clic derecho: [(texto, funcion(fila)), …]."""
        self._acciones = acciones

    def con_resumen(self, fn: Callable[[list[dict]], str]) -> None:
        """Texto de pie que resume las filas a la vista (ej. total en plata)."""
        self._resumen_pie = fn

    # --------------------------------------------------------- ancho de columnas

    def _restaurar_anchos(self) -> None:
        if not self._id_tabla:
            return
        s = QSettings()
        for i in self._cols_interactivas:
            ancho = s.value(f"tablas/{self._id_tabla}/col{i}")
            try:
                ancho = int(ancho)
            except (TypeError, ValueError):
                continue
            if 40 <= ancho <= 900:
                self.tabla.setColumnWidth(i, ancho)

    def _guardar_ancho(self, indice: int, _viejo: int, nuevo: int) -> None:
        if not self._id_tabla or indice not in self._cols_interactivas or nuevo <= 0:
            return
        QSettings().setValue(f"tablas/{self._id_tabla}/col{indice}", int(nuevo))

    # ------------------------------------------------------------------ datos

    def cargar(self, filas: list[dict]) -> None:
        self._todo = filas
        self._render()

    def _render(self) -> None:
        texto = self.busqueda.text()
        filas = ordenar_por_busqueda(
            texto, self._todo,
            codigo=lambda f: str(f.get(self._clave_codigo) or ""),
            nombre=lambda f: str(f.get(self._clave_nombre) or ""),
        )
        # si el usuario eligió una columna para ordenar, manda sobre la relevancia
        if self._orden_col is not None:
            clave = self._cols[self._orden_col].orden
            filas = sorted(filas, key=lambda f: _ordenable(clave(f)), reverse=self._orden_desc)

        self._modelo.poner(filas)
        self._pila.setCurrentIndex(1 if not filas else 0)

        total = len(self._todo)
        base = f"{len(filas)} de {total}" if texto else f"{total} en total"
        extra = f"  ·  {self._resumen_pie(filas)}" if self._resumen_pie and filas else ""
        self.contador.setText(base + extra)
        self.seleccion.emit(None)

    def _ordenar_por(self, col: int) -> None:
        if self._orden_col == col:
            self._orden_desc = not self._orden_desc
        else:
            self._orden_col, self._orden_desc = col, False
        self.tabla.horizontalHeader().setSortIndicatorShown(True)
        self.tabla.horizontalHeader().setSortIndicator(
            col, Qt.SortOrder.DescendingOrder if self._orden_desc else Qt.SortOrder.AscendingOrder)
        self._render()

    # ------------------------------------------------------------------ eventos

    def fila_activa(self) -> dict | None:
        idx = self.tabla.currentIndex()
        return self._modelo.fila(idx.row()) if idx.isValid() else None

    def _doble_clic(self, index: QModelIndex) -> None:
        fila = self._modelo.fila(index.row())
        if fila is not None:
            self.elegida.emit(fila)

    def _cambio_fila(self, actual: QModelIndex, _previo: QModelIndex) -> None:
        self.seleccion.emit(self._modelo.fila(actual.row()) if actual.isValid() else None)

    def _menu_contextual(self, punto) -> None:
        if not self._acciones:
            return
        idx = self.tabla.indexAt(punto)
        fila = self._modelo.fila(idx.row())
        if fila is None:
            return
        self.tabla.selectRow(idx.row())
        menu = QMenu(self)
        for texto, fn in self._acciones:
            act = QAction(texto, menu)
            act.triggered.connect(lambda _=False, f=fila, g=fn: g(f))
            menu.addAction(act)
        menu.exec(self.tabla.viewport().mapToGlobal(punto))

    def keyPressEvent(self, e) -> None:
        if e.key() == Qt.Key.Key_Escape and self.busqueda.text():
            self.busqueda.clear()
            return
        super().keyPressEvent(e)

    def enfocar_busqueda(self) -> None:
        self.busqueda.setFocus()
        self.busqueda.selectAll()


def _ordenable(v):
    """Clave de orden robusta: None al final, números como números, texto sin
    tildes ni mayúsculas."""
    if v is None:
        return (2, 0.0, "")
    if isinstance(v, bool):
        return (1, float(v), "")
    if isinstance(v, (int, float)):
        return (0, float(v), "")
    return (1, 0.0, normalizar_texto(str(v)))
