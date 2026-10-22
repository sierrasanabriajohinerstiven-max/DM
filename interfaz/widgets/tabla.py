"""Tabla de solo lectura sobre una lista de diccionarios.

La usan Inventario, Clientes, Fiado, Facturas, Historial, Configuración. Cada
pantalla define sus columnas y le pasa las filas ya cargadas. La tabla se
encarga de: buscar, ordenar al hacer clic en una cabecera, el menú de clic
derecho, el estado vacío y el contador de abajo.
"""

from __future__ import annotations

import unicodedata
from html import escape
from typing import Any, Callable

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QSettings, Qt, Signal
from PySide6.QtGui import (
    QAbstractTextDocumentLayout,
    QAction,
    QColor,
    QPalette,
    QTextDocument,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMenu,
    QStackedLayout,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from interfaz.widgets.baldosa import Baldosa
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

    def rowCount(self, parent=QModelIndex()) -> int:  # noqa: B008 (la firma de Qt: un indice vacio)
        return 0 if parent.isValid() else len(self._filas)

    def columnCount(self, parent=QModelIndex()) -> int:  # noqa: B008 (la firma de Qt: un indice vacio)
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


def _plegar(car: str) -> str:
    """Un carácter en minúscula y sin tilde. Para casi todo el texto latino
    devuelve un solo carácter, así que las posiciones se conservan."""
    d = unicodedata.normalize("NFKD", car.lower())
    return "".join(c for c in d if not unicodedata.combining(c))


def _tramos_coincidencia(texto: str, consulta: str) -> list[tuple[int, int]]:
    """Los (inicio, fin) de `texto` que casan con alguna palabra de `consulta`,
    comparando sin tildes ni mayúsculas. Se usa para poner esos tramos en
    negrita en la lista de resultados."""
    palabras = [p for p in normalizar_texto(consulta).split() if len(p) >= 2]
    if not palabras:
        return []
    plegados = [_plegar(c) for c in texto]
    plano = "".join(plegados)
    mapa: list[int] = []
    for i, f in enumerate(plegados):
        mapa.extend([i] * len(f))
    tramos: list[tuple[int, int]] = []
    for palabra in palabras:
        desde = 0
        while (j := plano.find(palabra, desde)) >= 0:
            tramos.append((mapa[j], mapa[j + len(palabra) - 1] + 1))
            desde = j + len(palabra)
    tramos.sort()
    fusionados: list[tuple[int, int]] = []
    for ini, fin in tramos:
        if fusionados and ini <= fusionados[-1][1]:
            fusionados[-1] = (fusionados[-1][0], max(fusionados[-1][1], fin))
        else:
            fusionados.append((ini, fin))
    return fusionados


def _html_resaltado(texto: str, tramos: list[tuple[int, int]]) -> str:
    partes: list[str] = []
    pos = 0
    for ini, fin in tramos:
        partes.append(escape(texto[pos:ini]))
        partes.append(f"<b>{escape(texto[ini:fin])}</b>")
        pos = fin
    partes.append(escape(texto[pos:]))
    return "".join(partes)


class _ResaltoDelegate(QStyledItemDelegate):
    """Pinta la celda igual que siempre, pero con la parte que coincide con la
    búsqueda en negrita. Solo se pone en las columnas de texto (no en las de
    números, alineadas a la derecha)."""

    def __init__(self, consulta: Callable[[], str], parent=None):
        super().__init__(parent)
        self._consulta = consulta

    def paint(self, painter, option, index) -> None:
        texto = index.data(Qt.ItemDataRole.DisplayRole) or ""
        tramos = _tramos_coincidencia(texto, self._consulta())
        if not tramos:
            super().paint(painter, option, index)
            return

        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        opt.text = ""
        estilo = opt.widget.style() if opt.widget else QApplication.style()
        estilo.drawControl(QStyle.ControlElement.CE_ItemViewItem, opt, painter, opt.widget)

        doc = QTextDocument()
        doc.setDefaultFont(opt.font)
        doc.setDocumentMargin(0)
        doc.setHtml(_html_resaltado(texto, tramos))

        seleccion = bool(opt.state & QStyle.StateFlag.State_Selected)
        rol = QPalette.ColorRole.HighlightedText if seleccion else QPalette.ColorRole.Text
        ctx = QAbstractTextDocumentLayout.PaintContext()
        ctx.palette.setColor(QPalette.ColorRole.Text, opt.palette.color(rol))

        rect = estilo.subElementRect(QStyle.SubElement.SE_ItemViewItemText, opt, opt.widget)
        painter.save()
        painter.translate(rect.left(), rect.top() + max(0, (rect.height() - doc.size().height()) / 2))
        painter.setClipRect(rect.translated(-rect.left(), -rect.top()))
        doc.documentLayout().draw(painter, ctx)
        painter.restore()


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
        icono_vacio: str = "",
        vacio_compacto: bool = False,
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
        cont = QWidget()
        # El layout nace dentro de su widget: sin padre, `addWidget` mostraba la tabla como una ventana suelta
        # (un parpadeo con barra de título) hasta que se le asignaba su sitio.
        self._pila = QStackedLayout(cont)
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

        # resaltar en negrita lo que casa con la búsqueda (solo columnas de texto)
        self._delegado_resalto = _ResaltoDelegate(self.busqueda.text, self.tabla)
        for i, col in enumerate(columnas):
            if not col.alinear_derecha:
                self.tabla.setItemDelegateForColumn(i, self._delegado_resalto)

        self._pila.addWidget(self.tabla)

        self._vacio = QWidget()                       # sin datos: la baldosa del apartado y el mensaje, al centro
        texto_vacio = QLabel(vacio)
        texto_vacio.setObjectName("ayuda")
        texto_vacio.setStyleSheet("font-size: 12pt;")
        texto_vacio.setWordWrap(not vacio_compacto)     # en una línea cabe y no se parte
        if vacio_compacto:                              # en una lista chica la baldosa va al lado, no encima
            cv = QHBoxLayout(self._vacio)
            cv.addStretch(1)
            if icono_vacio:
                cv.addWidget(Baldosa(icono_vacio, 44), 0, Qt.AlignmentFlag.AlignVCenter)
            cv.addWidget(texto_vacio)
            cv.addStretch(1)
        else:
            cv = QVBoxLayout(self._vacio)
            cv.addStretch(1)
            if icono_vacio:
                cv.addWidget(Baldosa(icono_vacio, 76), 0, Qt.AlignmentFlag.AlignHCenter)
                cv.addSpacing(12)
            texto_vacio.setAlignment(Qt.AlignmentFlag.AlignCenter)
            cv.addWidget(texto_vacio)
            cv.addStretch(1)
        self._pila.addWidget(self._vacio)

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
