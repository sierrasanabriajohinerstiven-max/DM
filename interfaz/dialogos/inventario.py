"""Diálogos de Inventario: alta/edición de producto, ingreso de mercancía,
ajuste de stock y libro de movimientos.

Las reglas están en los controllers y no se repiten aquí:
- `producto_controller.crear/editar` valida código y código de barras únicos.
- El stock NO se edita en el formulario: en el alta entra como "producción" y
  después solo se mueve con un ingreso o un ajuste, para que el libro siempre
  explique de dónde salió cada diferencia.
- El ajuste EXIGE motivo.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget)

from controllers.categoria_controller import CategoriaController
from controllers.inventario_controller import InventarioController
from controllers.producto_controller import ProductoController
from interfaz import tema
from interfaz.dialogos.base import DialogoBase, botonera, botonera_cerrar, franja_titulo
from interfaz.util import cant_unidad
from interfaz.widgets.campos import SpinPesos
from interfaz.dialogos.mensaje import Mensaje

UNIDADES_SUGERIDAS = ["unidad", "libra", "kilo", "litro", "gramo", "metro",
                      "docena", "paquete", "rollo", "bolsa", "caja"]


def _spin_pesos(maximo: int = 99_999_999) -> SpinPesos:
    return SpinPesos(maximo=maximo)


class _FilaPresentacion(QFrame):
    """Una forma de vender el producto además de la unidad suelta: una caja, una
    canastilla, una paca… Se muestra como una tarjeta con frases claras:

        Se llama  [Canastilla]                     [ Quitar ]
        Una trae  [24] unidades          Precio de la canastilla  [$ 55.000]
        ( ) Es la forma en que más lo vendo
    """

    quitar = Signal(object)
    marcada_defecto = Signal(object)

    def __init__(self, unidad_fn, nombre="", factor=1, precio=0, predet=False):
        super().__init__()
        self._unidad_fn = unidad_fn
        self.setObjectName("tarjetaPresentacion")
        self.setStyleSheet(
            f"#tarjetaPresentacion {{ border: 1px solid {tema.BORDE}; "
            f"border-radius: 8px; background: {tema.SUPERFICIE}; }}")
        caja = QVBoxLayout(self)
        caja.setContentsMargins(12, 10, 12, 10)
        caja.setSpacing(8)

        # todos los widgets primero; las señales al final (evita que un setValue
        # de arranque dispare refrescar_unidad antes de tener las etiquetas)
        self.nombre = QLineEdit(nombre)
        self.nombre.setPlaceholderText("Canastilla, Paca, Caja…")
        self.factor = QSpinBox()
        self.factor.setRange(1, 100000)
        self.factor.setValue(max(1, int(round(factor or 1))))
        self.factor.setFixedWidth(78)
        self._u = QLabel()
        self._u.setStyleSheet(f"color: {tema.TEXTO_SUAVE};")
        self._lbl_precio = QLabel("Precio")
        self.precio = _spin_pesos()
        self.precio.setValue(int(precio))
        self.precio.setFixedWidth(130)
        self.defecto = QCheckBox("Es la forma en que más vendo este producto")
        self.defecto.setChecked(predet)
        b = QPushButton("Quitar")
        b.setObjectName("enlace")
        b.setAutoDefault(False)

        # --- fila 1: nombre + quitar ---
        f1 = QHBoxLayout()
        f1.setSpacing(8)
        f1.addWidget(QLabel("Se llama"))
        f1.addWidget(self.nombre, 1)
        f1.addWidget(b)
        caja.addLayout(f1)

        # --- fila 2: cuántas trae + precio ---
        f2 = QHBoxLayout()
        f2.setSpacing(8)
        f2.addWidget(QLabel("Una trae"))
        f2.addWidget(self.factor)
        f2.addWidget(self._u)
        f2.addStretch(1)
        f2.addWidget(self._lbl_precio)
        f2.addWidget(self.precio)
        caja.addLayout(f2)

        # --- fila 3: la más común ---
        caja.addWidget(self.defecto)

        self.refrescar_unidad()
        self.nombre.textChanged.connect(self.refrescar_unidad)
        self.factor.valueChanged.connect(self.refrescar_unidad)
        self.defecto.toggled.connect(
            lambda on: self.marcada_defecto.emit(self) if on else None)
        b.clicked.connect(lambda: self.quitar.emit(self))

    def refrescar_unidad(self) -> None:
        base = self._unidad_fn()
        n = self.factor.value()
        plural = cant_unidad(n, base).split(" ", 1)[-1]
        if base == "unidad":
            plural = ("unidad" if n == 1 else "unidades") + " sueltas"
        self._u.setText(plural)
        nom = self.nombre.text().strip().lower()
        self._lbl_precio.setText(f"Precio de la {nom}" if nom
                                 else "Precio de esta presentación")

    def datos(self) -> dict | None:
        nom = self.nombre.text().strip()
        if not nom:
            return None
        return {"nombre": nom, "factor": self.factor.value(),
                "precio": self.precio.value(), "es_predeterminada": self.defecto.isChecked()}


class DialogoProducto(DialogoBase):
    """Alta (producto=None) o edición de un producto."""

    def __init__(self, servicio, producto: dict | None = None, parent: QWidget | None = None):
        super().__init__(parent)
        self.servicio = servicio
        self.producto = producto
        self.es_nuevo = producto is None
        self.setWindowTitle("Nuevo producto" if self.es_nuevo else f"Editar · {producto['nombre']}")
        self.setMinimumWidth(720)
        self._filas_pres: list[_FilaPresentacion] = []

        # El formulario puede crecer (muchas presentaciones): va dentro de un
        # área con scroll para no salirse de la pantalla. Los botones quedan
        # fijos abajo.
        marco = QVBoxLayout(self)
        marco.setContentsMargins(0, 0, 0, 0)
        marco.setSpacing(0)
        marco.addWidget(franja_titulo('inventario', self.windowTitle(), True))

        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        lienzo = QWidget()
        area.setWidget(lienzo)
        marco.addWidget(area, 1)

        raiz = QVBoxLayout(lienzo)
        raiz.setContentsMargins(20, 20, 20, 4)
        raiz.setSpacing(12)
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        raiz.addLayout(form)

        self.codigo = QLineEdit()
        self.codigo.setPlaceholderText("se pone solo — lo puedes cambiar")
        form.addRow("Código", self.codigo)

        self.nombre = QLineEdit()
        self.nombre.setPlaceholderText("cómo lo conoces: «Arroz Diana 500 g»")
        form.addRow("Nombre*", self.nombre)

        self.categoria = QComboBox()
        self.categoria.addItem("— Sin categoría —", userData=None)
        btn_cat = QPushButton("Nueva…")
        btn_cat.setAutoDefault(False)
        btn_cat.clicked.connect(self._nueva_categoria)
        fila_cat = QHBoxLayout()
        fila_cat.addWidget(self.categoria, 1)
        fila_cat.addWidget(btn_cat)
        form.addRow("Categoría", self._envolver(fila_cat))

        self.precio = _spin_pesos()
        form.addRow("Precio (unidad suelta)", self.precio)

        self.unidad = QComboBox()
        self.unidad.setEditable(True)
        self.unidad.addItems(UNIDADES_SUGERIDAS)
        self.unidad.currentTextChanged.connect(
            lambda _: [f.refrescar_unidad() for f in self._filas_pres])
        form.addRow("Se controla en", self.unidad)
        ayuda_u = QLabel("¿Vendes este producto por unidades, por libras, por litros…?")
        ayuda_u.setObjectName("ayuda")
        ayuda_u.setWordWrap(True)
        form.addRow("", ayuda_u)

        self.minimo = QSpinBox()
        self.minimo.setRange(0, 999999)
        self.minimo.setValue(15)
        form.addRow("Avísame cuando queden menos de", self.minimo)

        # El código de barras se conserva en la base pero no se muestra: sin
        # lector no aporta nada y es un campo más que confunde.
        self.barras = QLineEdit()

        if self.es_nuevo:
            self.stock_inicial = QDoubleSpinBox()
            self.stock_inicial.setRange(0, 9_999_999)
            self.stock_inicial.setDecimals(0)
            form.addRow("Stock con el que empieza", self.stock_inicial)
        else:
            form.addRow("Stock actual", QLabel(
                f"{cant_unidad(producto['stock'], producto['unidad_texto'])}  "
                "(se cambia con «Ingresó mercancía» o «Ajustar»)"))

        # ---- Presentaciones ----
        et = QLabel("¿También lo vendes por bulto, canastilla, paca…?")
        et.setObjectName("seccionTitulo")
        et.setWordWrap(True)
        raiz.addWidget(et)
        ayuda_p = QLabel("Esto es opcional. Sirve para vender de a varios de un solo "
                         "toque: agregas la forma (ej. «Canastilla»), dices cuántas "
                         "unidades trae (ej. 24) y su precio. Al descontar del stock "
                         "la app hace la cuenta sola.")
        ayuda_p.setObjectName("ayuda")
        ayuda_p.setWordWrap(True)
        raiz.addWidget(ayuda_p)

        self._caja_pres = QVBoxLayout()
        self._caja_pres.setSpacing(8)
        self._caja_pres.setContentsMargins(0, 4, 0, 4)
        raiz.addLayout(self._caja_pres)

        b_add = QPushButton("＋  Agregar una forma de vender")
        b_add.setObjectName("enlace")
        b_add.setAutoDefault(False)
        b_add.clicked.connect(lambda: self._fila_presentacion())
        raiz.addWidget(b_add, 0, Qt.AlignmentFlag.AlignLeft)

        self._aviso = QLabel("")
        self._aviso.setObjectName("chipAdvertencia")
        self._aviso.setWordWrap(True)
        self._aviso.hide()
        raiz.addWidget(self._aviso)
        raiz.addStretch(1)

        # ---- pie fijo con los botones ----
        pie = QFrame()
        pie.setObjectName("piePeqDialogo")
        pl = QHBoxLayout(pie)
        pl.setContentsMargins(20, 10, 20, 12)
        linea = QFrame()
        linea.setFixedHeight(1)
        linea.setStyleSheet(f"background: {tema.BORDE};")
        marco.addWidget(linea)
        botones = botonera("Guardar")
        botones.accepted.connect(self._guardar)
        botones.rejected.connect(self.reject)
        pl.addWidget(botones)
        marco.addWidget(pie)

        # que no se pase de alto en pantallas chicas
        pantalla = QApplication.primaryScreen()
        if pantalla is not None:
            self.setMaximumHeight(int(pantalla.availableGeometry().height() * 0.9))
        self.resize(780, 620)

        self._cargar_categorias()
        if self.es_nuevo:
            # el código se propone solo (el siguiente libre); el usuario lo cambia si quiere
            self.servicio.ejecutar(
                ProductoController().siguiente_codigo,
                al_terminar=self.seguro(self._proponer_codigo),
            )
        else:
            self._rellenar()
        self.nombre.editingFinished.connect(self._buscar_duplicados)

    # ------------------------------------------------------------------ armado

    @staticmethod
    def _envolver(layout) -> QWidget:
        w = QWidget()
        w.setLayout(layout)
        layout.setContentsMargins(0, 0, 0, 0)
        return w

    def _fila_presentacion(self, nombre="", factor=1, precio=0, predet=False) -> None:
        f = _FilaPresentacion(lambda: self.unidad.currentText() or "unidad",
                              nombre, factor, precio, predet)
        f.quitar.connect(self._quitar_presentacion)
        f.marcada_defecto.connect(self._solo_una_defecto)
        self._filas_pres.append(f)
        self._caja_pres.addWidget(f)

    def _quitar_presentacion(self, fila: "_FilaPresentacion") -> None:
        self._filas_pres.remove(fila)
        fila.deleteLater()

    def _solo_una_defecto(self, elegida: "_FilaPresentacion") -> None:
        for f in self._filas_pres:
            if f is not elegida and f.defecto.isChecked():
                f.defecto.setChecked(False)

    def _proponer_codigo(self, codigo: str) -> None:
        if not self.codigo.text().strip():
            self.codigo.setText(codigo)

    def _cargar_categorias(self) -> None:
        for c in CategoriaController().listar():
            self.categoria.addItem(c["nombre"], userData=c["id"])

    def _rellenar(self) -> None:
        p = self.producto
        self.codigo.setText(p["codigo"])
        self.nombre.setText(p["nombre"])
        self.precio.setValue(int(round(p["precio"])))
        self.unidad.setCurrentText(p["unidad_base"])
        self.minimo.setValue(int(p["stock_minimo"]))
        self.barras.setText(p.get("codigo_barras") or "")
        if p.get("categoria_id"):
            i = self.categoria.findData(p["categoria_id"])
            if i >= 0:
                self.categoria.setCurrentIndex(i)
        for pr in p.get("presentaciones", []):
            self._fila_presentacion(pr["nombre"], pr["factor"], pr["precio"], pr["es_predeterminada"])

    # ------------------------------------------------------------------ acciones

    def _nueva_categoria(self) -> None:
        from PySide6.QtWidgets import QInputDialog

        nombre, ok = QInputDialog.getText(self, "Nueva categoría", "Nombre de la categoría:")
        if not ok or not nombre.strip():
            return
        res = CategoriaController().crear(nombre)
        if not res.get("ok"):
            Mensaje.warning(self, "Categoría", res.get("error", "No se pudo crear."))
            return
        self.categoria.addItem(res["nombre"], userData=res["id"])
        self.categoria.setCurrentIndex(self.categoria.count() - 1)

    def _buscar_duplicados(self) -> None:
        nombre = self.nombre.text().strip()
        if len(nombre) < 3:
            self._aviso.hide()
            return
        excluir = 0 if self.es_nuevo else self.producto["id"]
        self.servicio.ejecutar(
            ProductoController().sugerir_duplicados, nombre, excluir,
            al_terminar=self.seguro(self._mostrar_duplicados),
        )

    def _mostrar_duplicados(self, parecidos: list) -> None:
        if not parecidos:
            self._aviso.hide()
            return
        nombres = ", ".join(f"{p['nombre']} ({p['codigo']})" for p in parecidos[:3])
        self._aviso.setText(f"¿No será uno de estos que ya tienes? {nombres}")
        self._aviso.show()

    def _presentaciones(self) -> list[dict]:
        return [d for f in self._filas_pres if (d := f.datos()) is not None]

    def _guardar(self) -> None:
        pc = ProductoController()
        pres = self._presentaciones()
        cat = self.categoria.currentData()
        barras = self.barras.text().strip() or None
        if self.es_nuevo and not self.codigo.text().strip():
            self.codigo.setText(pc.siguiente_codigo())
        if self.es_nuevo:
            res = pc.crear(
                self.codigo.text(), self.nombre.text(), float(self.precio.value()),
                float(self.stock_inicial.value()), self.unidad.currentText(),
                float(self.minimo.value()), cat, barras, pres,
            )
        else:
            res = pc.editar(
                self.producto["id"], self.codigo.text(), self.nombre.text(),
                float(self.precio.value()), self.unidad.currentText(),
                float(self.minimo.value()), cat, barras, pres,
            )
        if not res.get("ok"):
            Mensaje.warning(self, "No se pudo guardar", res.get("error", "Revisa los datos."))
            return
        self.accept()


class DialogoStock(QDialog):
    """modo='produccion' (entra mercancía) o 'ajuste' (cuadre contra el conteo)."""

    def __init__(self, producto: dict, modo: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.producto = producto
        self.modo = modo
        es_ajuste = modo == "ajuste"
        self.setWindowTitle(("Ajustar stock · " if es_ajuste else "Ingresó mercancía · ") + producto["nombre"])
        self.setMinimumWidth(440)

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(20, 20, 20, 16)
        raiz.setSpacing(12)
        raiz.addWidget(franja_titulo('inventario', self.windowTitle(), False))
        enc = QLabel(f"{producto['nombre']}\n"
                     f"Stock actual: {cant_unidad(producto['stock'], producto['unidad_texto'])}")
        enc.setStyleSheet("font-weight: 600;")
        raiz.addWidget(enc)
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        raiz.addLayout(form)

        self.cantidad = QDoubleSpinBox()
        self.cantidad.setDecimals(0)
        if es_ajuste:
            self.cantidad.setRange(0, 9_999_999)
            self.cantidad.setValue(producto["stock"])
            form.addRow("Stock real (lo que contaste)", self.cantidad)
            ayuda = "Se registra la diferencia contra el stock actual, con el motivo."
        else:
            self.cantidad.setRange(1, 9_999_999)
            self.cantidad.setValue(1)
            form.addRow("¿Cuánto entró?", self.cantidad)
            ayuda = "Suma al stock. Queda anotado en el libro de movimientos."

        self.motivo = QPlainTextEdit()
        self.motivo.setPlaceholderText(
            "Motivo (obligatorio en un ajuste)" if es_ajuste
            else "Motivo — de dónde vino (opcional)")
        self.motivo.setMaximumHeight(70)
        form.addRow("Motivo", self.motivo)

        a = QLabel(ayuda)
        a.setObjectName("ayuda")
        a.setWordWrap(True)
        raiz.addWidget(a)

        botones = botonera("Registrar")
        botones.accepted.connect(self._registrar)
        botones.rejected.connect(self.reject)
        raiz.addWidget(botones)

    def _registrar(self) -> None:
        ic = InventarioController()
        motivo = self.motivo.toPlainText()
        if self.modo == "ajuste":
            res = ic.registrar_ajuste(self.producto["id"], self.cantidad.value(), motivo)
        else:
            res = ic.registrar_produccion(self.producto["id"], self.cantidad.value(), motivo)
        if not res.get("ok"):
            Mensaje.warning(self, "No se registró", res.get("error", "Revisa los datos."))
            return
        self.accept()


class DialogoMovimientos(QDialog):
    """El libro de movimientos de un producto. Solo lectura."""

    def __init__(self, producto: dict, movimientos: list[dict], parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle(f"Movimientos · {producto['nombre']}")
        self.resize(640, 420)
        raiz = QVBoxLayout(self)
        raiz.addWidget(franja_titulo('inventario', self.windowTitle(), False))

        tabla = QTableWidget(len(movimientos), 4)
        tabla.setHorizontalHeaderLabels(["Fecha", "Tipo", "Cambio", "Motivo"])
        tabla.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        tabla.verticalHeader().setVisible(False)
        tabla.setEditTriggers(tabla.EditTrigger.NoEditTriggers)
        for r, m in enumerate(movimientos):
            cambio = f"{'+' if m['cantidad'] > 0 else ''}{m['cantidad']:g}  (queda {m['stock_resultante']:g})"
            for c, txt in enumerate([m["fecha"], m["tipo_etiqueta"], cambio, m["motivo"]]):
                tabla.setItem(r, c, QTableWidgetItem(str(txt)))
        raiz.addWidget(tabla)

        if not movimientos:
            raiz.addWidget(QLabel("Este producto todavía no tiene movimientos."))

        cerrar = botonera_cerrar()
        cerrar.rejected.connect(self.reject)
        raiz.addWidget(cerrar)
