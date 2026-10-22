"""Vender — la pantalla más usada.

Buscar producto → elegir presentación → cantidad → se suma a la venta.
Cobrar en efectivo y/o transferencia; lo que falte queda como fiado (y entonces
sí hace falta un cliente).

La regla la pone el controller (`venta_controller.crear_venta_directa`): valida
stock en unidad base, corta si el cliente está bloqueado por mora, exige cliente
solo si queda saldo, y guarda copia del factor y el nombre de la presentación en
cada línea. Esta pantalla enseña todo eso antes, pero confía en el `{"ok": ...}`.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QButtonGroup,
    QComboBox,
    QCompleter,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QVBoxLayout,
    QWidget)

from controllers.producto_controller import ProductoController
from controllers.cliente_controller import ClienteController
from controllers.venta_controller import VentaController
from interfaz import iconos, tema
from interfaz.widgets.baldosa import Baldosa
from interfaz.paginas.base import PaginaBase
from interfaz.util import cant_unidad, ordenar_por_busqueda, pesos
from interfaz.widgets.campos import SpinPesos
from interfaz.widgets.etiqueta import EtiquetaCorta
from interfaz.dialogos.mensaje import Mensaje


def _cargar_clientes_vender() -> list[dict]:
    """Corre en un hilo. Solo lo que Vender necesita del cliente."""
    return [
        {"id": c.id, "nombre": c.nombre, "identificacion": c.identificacion or "",
         "telefono": c.telefono or "", "es_tienda": bool(c.es_tienda)}
        for c in ClienteController().listar()
    ]


class _Linea(QWidget):
    """Una fila del carrito. Es un QWidget solo para emitir señales; sus celdas
    se colocan una por columna en la tabla.

    La celda "Producto" trae el nombre y, SOLO si el producto tiene
    presentaciones (canastilla, paca…), un desplegable pequeño debajo para
    elegir cómo se vende. Los productos normales no muestran nada de eso."""

    cambio = Signal()
    quitar = Signal(object)

    ALTO_SIMPLE = 52
    ALTO_CON_PRESENTACION = 74

    def __init__(self, producto: dict):
        super().__init__()
        self.producto = producto
        presentaciones = producto.get("presentaciones") or []

        # ---- celda "Producto": nombre (+ desplegable si hay presentaciones) ----
        self.celda_producto = QWidget()
        cp = QVBoxLayout(self.celda_producto)
        cp.setContentsMargins(8, 4, 4, 4)
        cp.setSpacing(3)
        self.nombre = EtiquetaCorta(producto["nombre"])
        cp.addWidget(self.nombre)

        if presentaciones:
            self.combo = QComboBox()
            self.combo.addItem(f"por {producto['unidad_texto']} suelta", userData=None)
            pre_sel = 0
            for i, pr in enumerate(presentaciones, start=1):
                self.combo.addItem(f"por {pr['nombre']}  (×{pr['factor']:g})", userData=pr)
                if pr["es_predeterminada"]:
                    pre_sel = i
            self.combo.setCurrentIndex(pre_sel)
            self.combo.setStyleSheet(
                "QComboBox { padding: 2px 8px; font-size: 9pt; }")
            self.combo.currentIndexChanged.connect(self._presentacion_cambio)
            cp.addWidget(self.combo)
        else:
            self.combo = None

        # cantidad: −  [n]  +  como un solo control (misma altura los tres).
        # El «−» en 1 quita el producto de la venta (ya no hay una «x» aparte).
        self.cant = QSpinBox()
        self.cant.setObjectName("cantidadVenta")
        self.cant.setRange(1, 99999)
        self.cant.setValue(1)
        self.cant.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self.cant.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self.cant.setFixedSize(44, 30)
        self.cant.valueChanged.connect(lambda _: self.cambio.emit())

        b_menos = QPushButton("−")
        b_menos.setObjectName("stepper")
        b_menos.setFixedSize(30, 30)
        b_menos.setToolTip("Uno menos  ·  en 1 quita el producto")
        b_menos.clicked.connect(self._bajar)
        b_mas = QPushButton("+")
        b_mas.setObjectName("stepper")
        b_mas.setFixedSize(30, 30)
        b_mas.setToolTip("Uno más")
        b_mas.clicked.connect(lambda: self.cant.setValue(self.cant.value() + 1))

        self.celda_cant = QWidget()
        cc = QHBoxLayout(self.celda_cant)
        cc.setContentsMargins(0, 0, 0, 0)
        cc.setSpacing(3)
        cc.addStretch(1)
        cc.addWidget(b_menos)
        cc.addWidget(self.cant)
        cc.addWidget(b_mas)
        cc.addStretch(1)

        # precio unitario: editable pero discreto (a veces se rebaja en el mostrador)
        self.precio = SpinPesos()
        self.precio.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self.precio.setToolTip("Precio por unidad. Se puede cambiar para esta venta.")
        self.precio.valueChanged.connect(lambda _: self.cambio.emit())

        self.subtotal = QLabel()
        self.subtotal.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.subtotal.setContentsMargins(6, 0, 10, 0)
        self.subtotal.setStyleSheet("font-weight: 600;")

        self._presentacion_cambio()  # precio inicial

    def _bajar(self) -> None:
        if self.cant.value() <= 1:
            self.quitar.emit(self)
        else:
            self.cant.setValue(self.cant.value() - 1)

    @property
    def alto(self) -> int:
        return self.ALTO_CON_PRESENTACION if self.combo is not None else self.ALTO_SIMPLE

    def celdas(self) -> list[QWidget]:
        return [self.celda_producto, self.celda_cant, self.precio, self.subtotal]

    # ------------------------------------------------------------------

    def _presentacion_cambio(self) -> None:
        pr = self.combo.currentData() if self.combo is not None else None
        precio = pr["precio"] if pr else self.producto["precio"]
        self.precio.setValue(int(round(precio)))
        self.cambio.emit()

    @property
    def factor(self) -> float:
        pr = self.combo.currentData() if self.combo is not None else None
        return float(pr["factor"]) if pr else 1.0

    @property
    def cantidad_base(self) -> float:
        return self.cant.value() * self.factor

    def valor(self) -> int:
        return self.cant.value() * self.precio.value()

    def refrescar_subtotal(self) -> None:
        self.subtotal.setText(pesos(self.valor()))

    def a_item(self) -> dict:
        pr = self.combo.currentData() if self.combo is not None else None
        return {
            "producto_id": self.producto["id"],
            "cantidad": self.cant.value(),
            "precio_unitario": self.precio.value(),
            "factor_presentacion": self.factor,
            "presentacion_id": pr["id"] if pr else None,
            "presentacion_nombre": pr["nombre"] if pr else None,
        }


class PaginaVender(PaginaBase):
    icono = "vender"
    titulo = "Vender"
    proposito = ("Busca los productos, revisa el total y cobra. Si el cliente no "
                 "paga todo, elígelo abajo y el resto le queda fiado.")
    refresca_siempre = True   # siempre muestra datos al día

    def __init__(self, servicio):
        super().__init__(servicio)
        self._catalogo: list[dict] = []
        self._clientes: list[dict] = []
        self._clientes_cargados = False
        self._lineas: list[_Linea] = []
        self._motor = None  # MotorFacturas, perezoso

        cuerpo = QHBoxLayout()
        cuerpo.setSpacing(16)
        cuerpo.addWidget(self._panel_busqueda(), 2)
        cuerpo.addWidget(self._panel_venta(), 3)
        self.contenido.addLayout(cuerpo, 1)

        self._buscar_timer = QTimer(self)
        self._buscar_timer.setSingleShot(True)
        self._buscar_timer.setInterval(220)
        self._buscar_timer.timeout.connect(self._filtrar)
        self._campo_busqueda.textChanged.connect(lambda _: self._buscar_timer.start())

        self._render_tabla()               # al abrir, el carrito está vacío: se ve el mensaje y no la tabla en blanco
        self._recalcular()

    def al_entrar(self) -> None:
        super().al_entrar()
        # siempre: si la caché sigue vigente es instantáneo; si algo la
        # invalidó (una venta, un cambio en Inventario) se relee sola
        self.refrescar()
        self._campo_busqueda.setFocus()
        self._campo_busqueda.selectAll()

    # ---------------------------------------------------------------- panels

    def _panel_busqueda(self) -> QWidget:
        caja = QFrame()
        caja.setObjectName("tarjeta")
        lay = QVBoxLayout(caja)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(10)

        self._campo_busqueda = QLineEdit()
        self._campo_busqueda.setPlaceholderText("Busca un producto por nombre o código…")
        self._campo_busqueda.setClearButtonEnabled(True)
        self._campo_busqueda.addAction(iconos.icono("buscar", tema.TEXTO_TENUE, 18),
                                       QLineEdit.ActionPosition.LeadingPosition)
        self._campo_busqueda.returnPressed.connect(self._enter_busqueda)
        lay.addWidget(self._campo_busqueda)

        self._resultados = QListWidget()
        self._resultados.setAlternatingRowColors(True)
        self._resultados.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._resultados.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._resultados.setWordWrap(False)
        self._resultados.setTextElideMode(Qt.TextElideMode.ElideRight)
        self._resultados.itemClicked.connect(self._agregar_desde_lista)
        self._resultados.itemActivated.connect(self._agregar_desde_lista)
        lay.addWidget(self._resultados, 1)

        ayuda = QLabel("Un clic en el producto lo agrega a la venta. Cada clic más "
                       "sube la cantidad (también con los botones −/+).")
        ayuda.setObjectName("ayuda")
        ayuda.setWordWrap(True)
        lay.addWidget(ayuda)
        return caja

    def _panel_venta(self) -> QWidget:
        caja = QFrame()
        caja.setObjectName("tarjeta")
        lay = QVBoxLayout(caja)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(12)

        # ---- ¿a quién se le vende? ----
        self._modo = "mostrador"
        fila_modo = QHBoxLayout()
        fila_modo.setSpacing(8)
        fila_modo.addWidget(QLabel("Venta a:"))
        self._grupo_modo = QButtonGroup(self)
        for clave, texto in (("mostrador", "Mostrador"),
                             ("cliente", "Un cliente"),
                             ("tienda", "Tienda mayorista")):
            b = QPushButton(texto)
            b.setCheckable(True)
            b.setChecked(clave == "mostrador")
            b.clicked.connect(lambda _=False, k=clave: self._cambiar_modo(k))
            self._grupo_modo.addButton(b)
            fila_modo.addWidget(b)
        fila_modo.addStretch(1)
        lay.addLayout(fila_modo)

        # 4 columnas: Producto (con la presentación adentro) · Cant. · Precio ·
        # Subtotal. Sin columna de "quitar": el «−» en 1 saca el producto.
        self._tabla = QTableWidget(0, 4)
        self._tabla.setHorizontalHeaderLabels(["Producto", "Cant.", "Precio", "Subtotal"])
        self._tabla.verticalHeader().setVisible(False)
        self._tabla.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self._tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._tabla.setShowGrid(False)
        self._tabla.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._tabla.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        cab = self._tabla.horizontalHeader()
        cab.setStretchLastSection(False)
        cab.setMinimumSectionSize(34)
        cab.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for col, ancho in ((1, 132), (2, 120), (3, 120)):
            cab.setSectionResizeMode(col, QHeaderView.ResizeMode.Fixed)
            self._tabla.setColumnWidth(col, ancho)
        # el título de cada columna alineado como su contenido (si no, "Cant."
        # queda a la izquierda y los botones −/+ centrados: se ven descuadrados)
        vc = Qt.AlignmentFlag.AlignVCenter
        for c, a in ((0, Qt.AlignmentFlag.AlignLeft), (1, Qt.AlignmentFlag.AlignHCenter),
                     (2, Qt.AlignmentFlag.AlignRight), (3, Qt.AlignmentFlag.AlignRight)):
            self._tabla.horizontalHeaderItem(c).setTextAlignment(a | vc)
        lay.addWidget(self._tabla, 1)

        self._vacio = QWidget()                          # carrito vacío: la baldosa y qué hacer
        cv = QVBoxLayout(self._vacio)
        cv.setContentsMargins(0, 8, 0, 8)
        cv.addStretch(1)
        cv.addWidget(Baldosa("vender", 64), 0, Qt.AlignmentFlag.AlignHCenter)
        cv.addSpacing(8)
        texto_vacio = QLabel("Busca un producto a la izquierda y dale doble clic (o Enter)\n"
                             "para agregarlo a la venta.")
        texto_vacio.setObjectName("ayuda")
        texto_vacio.setAlignment(Qt.AlignmentFlag.AlignCenter)
        cv.addWidget(texto_vacio)
        cv.addStretch(1)
        lay.addWidget(self._vacio, 1)

        # ---- Total ----
        fila_total = QHBoxLayout()
        fila_total.addStretch(1)
        t = QLabel("Total a cobrar:")
        t.setStyleSheet("font-size: 12pt;")
        fila_total.addWidget(t)
        self._lbl_total = QLabel("$0")
        self._lbl_total.setObjectName("cifra")
        fila_total.addWidget(self._lbl_total)
        lay.addLayout(fila_total)

        # ---- Cómo paga ----
        # Por defecto se asume que paga TODO en efectivo: el campo se llena solo
        # con el total y "Cobrar" ya funciona. Solo se toca si paga distinto.
        self._pago_tocado = False

        fila_pago = QHBoxLayout()
        fila_pago.setSpacing(10)
        fila_pago.addWidget(QLabel("Paga en efectivo"))
        self._efectivo = SpinPesos(maximo=999_999_999, paso=1000)
        self._efectivo.setMinimumWidth(130)
        self._efectivo.valueChanged.connect(self._pago_editado)
        fila_pago.addWidget(self._efectivo)

        fila_pago.addSpacing(24)
        self._lbl_transfer = QLabel("y transferencia")
        fila_pago.addWidget(self._lbl_transfer)
        self._transfer = SpinPesos(maximo=999_999_999, paso=1000)
        self._transfer.setMinimumWidth(130)
        self._transfer.valueChanged.connect(self._pago_editado)
        fila_pago.addWidget(self._transfer)

        fila_pago.addSpacing(24)
        self._btn_pago_exacto = QPushButton("Pago justo")
        self._btn_pago_exacto.setObjectName("enlace")
        self._btn_pago_exacto.setToolTip("Poner el efectivo igual al total")
        self._btn_pago_exacto.clicked.connect(self._pago_exacto)
        fila_pago.addWidget(self._btn_pago_exacto)
        fila_pago.addStretch(1)
        lay.addLayout(fila_pago)

        for spin in (self._efectivo, self._transfer):
            spin.lineEdit().returnPressed.connect(self._enter_en_pago)

        # ---- Estado del pago + cliente ----
        self._lbl_estado = QLabel("")
        self._lbl_estado.setWordWrap(True)
        lay.addWidget(self._lbl_estado)

        fila_cli = QHBoxLayout()
        fila_cli.setSpacing(10)
        self._lbl_cliente = QLabel("Cliente:")
        fila_cli.addWidget(self._lbl_cliente)
        self._cliente = QComboBox()
        self._cliente.setEditable(True)
        self._cliente.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self._cliente.addItem("", userData=None)
        le = self._cliente.lineEdit()
        le.setPlaceholderText("Escribe el nombre del cliente…")
        le.setClearButtonEnabled(True)
        le.installEventFilter(self)          # al enfocar: selecciona todo (así al escribir se reemplaza)
        # autocompletar por trozo (no solo por el principio del nombre)
        comp = self._cliente.completer()
        comp.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        comp.setFilterMode(Qt.MatchFlag.MatchContains)
        comp.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self._cliente.currentIndexChanged.connect(lambda _: self._recalcular())
        le.textChanged.connect(lambda _: self._recalcular())
        le.editingFinished.connect(self._sincronizar_cliente)
        fila_cli.addWidget(self._cliente, 1)
        self._btn_nuevo_cli = QPushButton("+ Nuevo")
        self._btn_nuevo_cli.setObjectName("enlace")
        self._btn_nuevo_cli.setToolTip("Registrar un cliente nuevo sin salir de la venta")
        self._btn_nuevo_cli.clicked.connect(self._nuevo_cliente)
        fila_cli.addWidget(self._btn_nuevo_cli)
        lay.addLayout(fila_cli)

        fila_botones = QHBoxLayout()
        fila_botones.setSpacing(10)
        self._btn_cancelar = QPushButton("Cancelar venta")
        self._btn_cancelar.setObjectName("peligro")
        self._btn_cancelar.clicked.connect(self._cancelar_venta)
        fila_botones.addWidget(self._btn_cancelar)
        self._btn_cobrar = QPushButton("  Cobrar")
        self._btn_cobrar.setObjectName("primario")
        self._btn_cobrar.setMinimumHeight(46)
        self._btn_cobrar.setIcon(iconos.icono("check", "#FFFFFF", 20))
        self._btn_cobrar.setToolTip("Registrar la venta y sacar el recibo")
        self._btn_cobrar.clicked.connect(self._cobrar)
        fila_botones.addWidget(self._btn_cobrar, 2)
        lay.addLayout(fila_botones)

        return caja

    # ---------------------------------------------------------------- datos

    def refrescar(self) -> None:
        if not self._catalogo:
            self._resultados.clear()
            self._resultados.addItem("Cargando catálogo…")
        # el catálogo y los clientes se cachean: la 2.ª vez que se entra a
        # Vender (o tras cada venta) ya no se vuelve a consultar la base
        self.servicio.ejecutar_cacheado(
            "catalogo", ProductoController().listar_dict,
            al_terminar=self._catalogo_listo, al_fallar=self._error_carga,
        )
        self.servicio.ejecutar_cacheado(
            "clientes_vender", _cargar_clientes_vender,
            al_terminar=self._clientes_listos,
            al_fallar=lambda m: (setattr(self, "_clientes_cargados", True),
                                 self._poblar_combo_cliente()),
        )

    def _catalogo_listo(self, productos: list[dict]) -> None:
        self._catalogo = [p for p in productos if p["stock"] > 0]
        self._filtrar()

    def _clientes_listos(self, clientes: list[dict]) -> None:
        self._clientes = clientes or []
        self._clientes_cargados = True
        self._poblar_combo_cliente()

    def _poblar_combo_cliente(self) -> None:
        """Llena el desplegable con los clientes que corresponden al modo:
        «Un cliente» → los de mostrador; «Tienda mayorista» → las tiendas. El
        primer ítem va en blanco: así el campo queda vacío y su placeholder
        invita a escribir; el autocompletar filtra por trozo del nombre."""
        quiere_tienda = self._modo == "tienda"
        actual = self._cliente.currentData()
        self._cliente.blockSignals(True)
        self._cliente.lineEdit().blockSignals(True)
        self._cliente.clear()
        self._cliente.addItem("", userData=None)

        de_este_modo = [c for c in self._clientes
                        if bool(c.get("es_tienda")) == quiere_tienda]
        for c in sorted(de_este_modo, key=lambda x: x["nombre"].lower()):
            extra = c.get("identificacion") or c.get("telefono") or ""
            etiqueta = f"{c['nombre']}  ({extra})" if extra else c["nombre"]
            self._cliente.addItem(etiqueta, userData=c["id"])

        que = "tiendas mayoristas" if quiere_tienda else "clientes"
        self._cliente.lineEdit().setPlaceholderText(
            f"No tienes {que} — toca «+ Nuevo»"
            if self._clientes_cargados and not de_este_modo
            else f"Escribe el nombre {'de la tienda' if quiere_tienda else 'del cliente'}…")

        # conservar la selección si el mismo cliente sigue en la lista; si no,
        # dejar el campo vacío
        if actual is not None and self._cliente.findData(actual) >= 0:
            self._cliente.setCurrentIndex(self._cliente.findData(actual))
        else:
            self._cliente.setCurrentIndex(0)
            self._cliente.setEditText("")
        self._cliente.lineEdit().blockSignals(False)
        self._cliente.blockSignals(False)

    def eventFilter(self, obj, event):
        from PySide6.QtCore import QEvent
        if obj is self._cliente.lineEdit() and event.type() == QEvent.Type.FocusIn:
            QTimer.singleShot(0, self._cliente.lineEdit().selectAll)
        return super().eventFilter(obj, event)

    def _sincronizar_cliente(self) -> None:
        """Si lo escrito señala a un único cliente de la lista, lo selecciona."""
        txt = self._cliente.currentText().strip().lower()
        if not txt or self._cliente.currentData() is not None:
            return
        coincidencias = [i for i in range(1, self._cliente.count())
                         if txt in self._cliente.itemText(i).lower()]
        if len(coincidencias) == 1:
            self._cliente.setCurrentIndex(coincidencias[0])

    def _cambiar_modo(self, modo: str) -> None:
        self._modo = modo
        if modo != "mostrador":
            self._poblar_combo_cliente()
            if not getattr(self, "_clientes_cargados", False):
                # aún no llegaron: forzar la carga (por si la caché falló)
                self.servicio.ejecutar(
                    _cargar_clientes_vender,
                    al_terminar=self._clientes_listos,
                    al_fallar=lambda m: Mensaje.warning(self, "Clientes", m))
        self._recalcular()

    def _nuevo_cliente(self) -> None:
        from interfaz.dialogos.cliente import DialogoCliente
        dlg = DialogoCliente(None, self)
        if not dlg.exec():
            return
        self.servicio.cache.invalidar("clientes_vender")
        self.servicio.ejecutar_cacheado(
            "clientes_vender", _cargar_clientes_vender,
            al_terminar=self._clientes_listos, al_fallar=lambda _m: None,
        )

    def _error_carga(self, mensaje: str) -> None:
        self._resultados.clear()
        self._resultados.addItem(mensaje)

    # ---------------------------------------------------------------- búsqueda

    def _filtrar(self) -> None:
        self._resultados.clear()
        texto = self._campo_busqueda.text()
        encontrados = ordenar_por_busqueda(
            texto, self._catalogo,
            codigo=lambda p: p["codigo"], nombre=lambda p: p["nombre"],
        )[:60]
        if not encontrados:
            self._resultados.addItem("Sin resultados." if texto else "Escribe para buscar.")
            return
        for p in encontrados:
            pred = next((pr for pr in p.get("presentaciones", [])
                         if pr.get("es_predeterminada")), None)
            extra = (f"   ·   {pred['nombre']} ×{pred['factor']:g} = {pesos(pred['precio'])}"
                     if pred else "")
            it = QListWidgetItem(
                f"{p['nombre']}\n"
                f"   {p['codigo']}  ·  {pesos(p['precio'])}  ·  "
                f"quedan {cant_unidad(p['stock'], p['unidad_texto'])}{extra}"
            )
            it.setData(Qt.ItemDataRole.UserRole, p)
            self._resultados.addItem(it)

    def _agregar_desde_lista(self, item: QListWidgetItem) -> None:
        producto = item.data(Qt.ItemDataRole.UserRole)
        if isinstance(producto, dict):
            self._agregar(producto)

    def _enter_busqueda(self) -> None:
        """Enter en el buscador: agrega el primer resultado de la lista."""
        if not self._campo_busqueda.text().strip() or self._resultados.count() < 1:
            return
        primero = self._resultados.item(0).data(Qt.ItemDataRole.UserRole)
        if isinstance(primero, dict):
            self._agregar(primero)
            self._campo_busqueda.clear()
            self._campo_busqueda.setFocus()

    # ---------------------------------------------------------------- carrito

    def _cancelar_venta(self) -> None:
        if self._lineas and Mensaje.question(
            self, "Cancelar venta", "¿Vaciar el carrito y empezar de cero?",
        ) != Mensaje.StandardButton.Yes:
            return
        self._limpiar()

    def _agregar(self, producto: dict) -> None:
        # Si ya está en el carrito por unidad suelta, solo sube la cantidad.
        for linea in self._lineas:
            mismo = linea.producto["id"] == producto["id"]
            suelto = linea.combo is None or linea.combo.currentData() is None
            if mismo and suelto:
                linea.cant.setValue(linea.cant.value() + 1)
                return
        linea = _Linea(producto)
        linea.cambio.connect(self._recalcular)
        linea.quitar.connect(self._quitar_linea)
        self._lineas.append(linea)
        self._render_tabla()
        self._recalcular()

    def _quitar_linea(self, linea: _Linea) -> None:
        self._lineas.remove(linea)
        self._render_tabla()
        self._recalcular()

    def _render_tabla(self) -> None:
        self._tabla.setRowCount(len(self._lineas))
        for r, linea in enumerate(self._lineas):
            for c, widget in enumerate(linea.celdas()):
                self._tabla.setCellWidget(r, c, widget)
            self._tabla.setRowHeight(r, linea.alto)
        hay = bool(self._lineas)
        self._tabla.setVisible(hay)
        self._vacio.setVisible(not hay)

    # ---------------------------------------------------------------- pago

    def _total(self) -> int:
        return sum(linea.valor() for linea in self._lineas)

    def _pago_editado(self, *_a) -> None:
        # el usuario tocó a mano un campo de pago: dejar de autollenar
        self._pago_tocado = True
        self._recalcular()

    def _pago_exacto(self) -> None:
        self._pago_tocado = False
        self._transfer.blockSignals(True)
        self._transfer.setValue(0)
        self._transfer.blockSignals(False)
        self._autollenar_efectivo(forzar=True)
        self._recalcular()

    def _enter_en_pago(self) -> None:
        if self._btn_cobrar.isEnabled():
            self._cobrar()

    def _autollenar_efectivo(self, forzar: bool = False) -> None:
        """Mientras el usuario no toque los campos de pago, el efectivo sigue al
        total (la venta normal: paga todo, en efectivo). Así "Cobrar" funciona
        sin pasos extra."""
        if self._pago_tocado and not forzar:
            return
        objetivo = max(0, self._total() - self._transfer.value())
        if self._efectivo.value() != objetivo:
            self._efectivo.blockSignals(True)
            self._efectivo.setValue(objetivo)
            self._efectivo.blockSignals(False)

    @staticmethod
    def _colores_estado() -> dict:
        """Se piden al usarlos (no al importar): cambian si la persona cambia de apariencia."""
        return {
            "ok": (tema.EXITO_FONDO, tema.EXITO),
            "aviso": (tema.ADVERTENCIA_FONDO, tema.ADVERTENCIA),
            "peligro": (tema.PELIGRO_FONDO, tema.PELIGRO),
        }

    def _estado(self, texto: str, nivel: str) -> None:
        """La línea de estado del pago, como una etiqueta de color (y oculta si no hay nada que decir)."""
        fondo, color = self._colores_estado()[nivel]
        self._lbl_estado.setText(texto)
        self._lbl_estado.setVisible(bool(texto))
        self._lbl_estado.setStyleSheet(
            f"background: {fondo}; color: {color}; border: 1px solid {color}; border-radius: 12px;"
            "padding: 9px 14px; font-weight: 600;")

    def _recalcular(self) -> None:
        self._sincronizar_cliente()
        for linea in self._lineas:
            linea.refrescar_subtotal()
        total = self._total()
        self._lbl_total.setText(pesos(total))
        self._autollenar_efectivo()

        recibido = self._efectivo.value() + self._transfer.value()
        falta = total - recibido
        hay = bool(self._lineas)
        con_cuenta = self._modo != "mostrador"
        cliente_id = self._cliente.currentData() if con_cuenta else None
        quien = self._cliente.currentText() if cliente_id is not None else (
            "La tienda" if self._modo == "tienda" else "El cliente")

        if not hay:
            self._estado("", "ok")
        elif recibido > total:
            cambio = recibido - total
            if cambio >= 100_000 and cambio >= 10 * total:        # casi seguro un cero o un numero de mas
                self._estado(f"Revisa el efectivo: recibes {pesos(recibido)} y devolverías {pesos(cambio)} de cambio. "
                             "¿Hay un número de más?", "peligro")
            else:
                self._estado(f"Recibe {pesos(recibido)}  ·  devuelve {pesos(cambio)} de cambio", "ok")
        elif falta <= 0:
            extra = f"  ·  a nombre de {self._cliente.currentText()}" if cliente_id is not None else ""
            self._estado(f"Pagado completo ✓{extra}", "ok")
        elif not con_cuenta:
            self._estado(f"Falta cobrar {pesos(falta)}. Sube el efectivo, o arriba elige "
                         "«Un cliente» / «Tienda mayorista» para dejarlo fiado.", "aviso")
        elif cliente_id is None:
            self._estado(f"Falta cobrar {pesos(falta)}. Elige a quién se le fía en la lista de arriba.", "aviso")
        else:
            self._estado(f"{quien} queda debiendo {pesos(falta)}", "aviso")

        # "pago distinto" aparece con carrito; el cliente, cuando la venta es a
        # nombre de alguien (o a mostrador pero quedó saldo)
        self._lbl_transfer.setVisible(hay)
        self._transfer.setVisible(hay)
        self._btn_pago_exacto.setVisible(hay and self._pago_tocado)
        mostrar_cli = con_cuenta
        self._lbl_cliente.setText("Tienda:" if self._modo == "tienda" else "Cliente:")
        self._lbl_cliente.setVisible(mostrar_cli)
        self._cliente.setVisible(mostrar_cli)
        self._btn_nuevo_cli.setVisible(mostrar_cli)

        self._btn_cobrar.setEnabled(hay)
        self._btn_cancelar.setEnabled(hay)
        self._btn_cobrar.setText(f"  Cobrar   {pesos(total)}" if hay else "  Cobrar")

    # ---------------------------------------------------------------- cobrar

    def _cobrar(self) -> None:
        items = [linea.a_item() for linea in self._lineas]
        total = self._total()
        transfer = min(self._transfer.value(), total)
        # El efectivo que CUENTA para la venta es como mucho lo que falta tras la
        # transferencia; lo que el cliente da de más es cambio, no parte del pago.
        efectivo = min(self._efectivo.value(), max(0, total - transfer))
        falta = total - efectivo - transfer

        con_cuenta = self._modo != "mostrador"
        cliente_id = self._cliente.currentData() if con_cuenta else None
        if con_cuenta and cliente_id is None:
            quien = "la tienda" if self._modo == "tienda" else "el cliente"
            Mensaje.information(
                self, "Falta elegir",
                f"Esta venta es a nombre de {quien}: elígelo en la lista de "
                "arriba (o toca «+ Nuevo» para registrarlo).",
            )
            return
        if falta > 0 and cliente_id is None:
            Mensaje.information(
                self, "Falta el cliente",
                "Va a quedar debiendo, así que arriba elige «Un cliente» o "
                "«Tienda mayorista» y selecciónalo.",
            )
            return

        self._btn_cobrar.setEnabled(False)
        self._btn_cobrar.setText("Guardando…")
        self.servicio.ejecutar(
            VentaController().crear_venta_directa,
            cliente_id, float(efectivo), float(transfer), items, None,
            al_terminar=self._venta_hecha,
            al_fallar=self._venta_fallo,
        )

    def _venta_fallo(self, mensaje: str) -> None:
        self._btn_cobrar.setEnabled(True)
        self._recalcular()
        Mensaje.warning(self, "No se pudo cobrar", mensaje)

    def _venta_hecha(self, resultado: dict) -> None:
        if not resultado.get("ok"):
            self._venta_fallo(resultado.get("error", "No se pudo registrar la venta."))
            return

        consecutivo = resultado["consecutivo"]
        venta_id = resultado["venta_id"]
        self._descontar_stock_local()   # antes de vaciar el carrito
        self._limpiar()
        self.window().avisar(f"Venta N.º {consecutivo:04d} registrada. Ya puedes cobrar la siguiente.")

        # La mayoría de las ventas de mostrador no necesitan factura impresa:
        # el aviso verde ya confirma, y quien la quiera la pide aquí. Enter o
        # Esc cierran sin hacer nada.
        eleccion = Mensaje.opciones(
            self, f"Venta N.º {consecutivo:04d}", "Venta registrada.", "¿Necesitas la factura?",
            [("No, gracias", "normal"), ("Ver / imprimir la factura", "principal")])
        if eleccion == "Ver / imprimir la factura":
            self._factura(venta_id)

    def _descontar_stock_local(self) -> None:
        """Baja el stock de lo recién vendido en la copia que tiene Vender, sin
        volver a leer las 2.600 filas de la base. La caché del catálogo se
        invalida para que Inventario (y la próxima entrada a Vender) sí lea
        los números frescos."""
        vendido: dict[int, float] = {}
        for linea in self._lineas:
            vendido[linea.producto["id"]] = vendido.get(linea.producto["id"], 0.0) + linea.cantidad_base
        for p in self._catalogo:
            if p["id"] in vendido:
                p["stock"] = max(0.0, p["stock"] - vendido[p["id"]])
        self._catalogo = [p for p in self._catalogo if p["stock"] > 0]
        self.servicio.cache.invalidar("catalogo")

    def _limpiar(self) -> None:
        self._lineas.clear()
        self._render_tabla()
        self._pago_tocado = False
        for spin in (self._efectivo, self._transfer):
            spin.blockSignals(True)
            spin.setValue(0)
            spin.blockSignals(False)
        self._modo = "mostrador"
        for b in self._grupo_modo.buttons():
            b.setChecked(b.text() == "Mostrador")
        self._cliente.setCurrentIndex(0)
        self._cliente.setEditText("")
        self._campo_busqueda.clear()
        self._filtrar()
        self._recalcular()

    # ---------------------------------------------------------------- factura

    def _asegurar_motor(self):
        if self._motor is None:
            from facturas.impresora import MotorFacturas
            self._motor = MotorFacturas(self)
        return self._motor

    def _factura(self, venta_id: int) -> None:
        self.servicio.ejecutar(
            VentaController().datos_factura, venta_id,
            al_terminar=self._con_factura,
            al_fallar=lambda m: Mensaje.warning(self, "Factura", m),
        )

    def _con_factura(self, datos: dict) -> None:
        if not datos.get("ok"):
            Mensaje.warning(self, "Factura", datos.get("error", "No se pudo armar la factura."))
            return
        from utils import temporales
        motor = self._asegurar_motor()
        temporal = temporales.ruta_pdf(f"DM_Factura_{datos['consecutivo']}")
        motor.exportar_pdf(
            datos, temporal,
            al_terminar=lambda r: self._previa_factura(r, datos),
            al_fallar=lambda m: Mensaje.warning(self, "Factura", m),
        )

    def _previa_factura(self, ruta_pdf: str, datos: dict) -> None:
        from interfaz.impresion import VistaPreviaPdf
        motor = self._asegurar_motor()
        VistaPreviaPdf(
            ruta_pdf, "Vista previa de la factura",
            al_imprimir=lambda: motor.imprimir(datos, ventana_padre=self),
            parent=self,
        ).exec()
