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

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from controllers.categoria_controller import CategoriaController
from controllers.inventario_controller import InventarioController
from controllers.producto_controller import ProductoController
from interfaz.dialogos.base import DialogoBase, botonera, botonera_cerrar
from interfaz.util import cant_unidad, pesos

UNIDADES_SUGERIDAS = ["unidad", "libra", "kilo", "litro", "gramo", "metro",
                      "docena", "paquete", "rollo", "bolsa", "caja"]


def _spin_pesos(maximo: int = 99_999_999) -> QSpinBox:
    s = QSpinBox()
    s.setRange(0, maximo)
    s.setSingleStep(50)
    s.setGroupSeparatorShown(True)
    s.setPrefix("$ ")
    s.setAlignment(Qt.AlignmentFlag.AlignRight)
    return s


class DialogoProducto(DialogoBase):
    """Alta (producto=None) o edición de un producto."""

    def __init__(self, servicio, producto: dict | None = None, parent: QWidget | None = None):
        super().__init__(parent)
        self.servicio = servicio
        self.producto = producto
        self.es_nuevo = producto is None
        self.setWindowTitle("Nuevo producto" if self.es_nuevo else f"Editar · {producto['nombre']}")
        self.setMinimumWidth(600)

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(20, 20, 20, 16)
        raiz.setSpacing(12)
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        raiz.addLayout(form)

        self.codigo = QLineEdit()
        form.addRow("Código*", self.codigo)

        self.nombre = QLineEdit()
        form.addRow("Nombre*", self.nombre)

        self.categoria = QComboBox()
        self.categoria.addItem("— Sin categoría —", userData=None)
        btn_cat = QPushButton("Nueva…")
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
        form.addRow("Se controla en", self.unidad)
        ayuda_u = QLabel("¿Vendes este producto por unidades, por libras, por litros…?")
        ayuda_u.setObjectName("ayuda")
        ayuda_u.setWordWrap(True)
        form.addRow("", ayuda_u)

        self.minimo = QSpinBox()
        self.minimo.setRange(0, 999999)
        self.minimo.setValue(15)
        form.addRow("Avísame cuando queden menos de", self.minimo)

        self.barras = QLineEdit()
        self.barras.setPlaceholderText("opcional — el que se escanea")
        form.addRow("Código de barras", self.barras)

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
        et = QLabel("Presentaciones (canastilla, paca…) — opcional")
        et.setStyleSheet("font-weight: 600; margin-top: 6px;")
        raiz.addWidget(et)
        self.tabla_pres = QTableWidget(0, 4)
        self.tabla_pres.setHorizontalHeaderLabels(
            ["Nombre", "= unidades", "Precio", "Por defecto"])
        cab = self.tabla_pres.horizontalHeader()
        cab.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for c in (1, 2, 3):
            cab.setSectionResizeMode(c, QHeaderView.ResizeMode.Fixed)
        self.tabla_pres.setColumnWidth(1, 120)
        self.tabla_pres.setColumnWidth(2, 130)
        self.tabla_pres.setColumnWidth(3, 100)
        self.tabla_pres.verticalHeader().setVisible(False)
        self.tabla_pres.verticalHeader().setDefaultSectionSize(40)
        self.tabla_pres.setMinimumHeight(130)
        raiz.addWidget(self.tabla_pres)
        ayuda_p = QLabel("«= unidades»: cuántas unidades sueltas trae una (ej. 1 canastilla = 24).")
        ayuda_p.setObjectName("ayuda")
        ayuda_p.setWordWrap(True)
        raiz.addWidget(ayuda_p)
        fila_pres = QHBoxLayout()
        b_add = QPushButton("Agregar presentación")
        b_add.clicked.connect(lambda: self._fila_presentacion())
        b_del = QPushButton("Quitar la elegida")
        b_del.clicked.connect(self._quitar_presentacion)
        fila_pres.addWidget(b_add)
        fila_pres.addWidget(b_del)
        fila_pres.addStretch(1)
        raiz.addLayout(fila_pres)

        self._aviso = QLabel("")
        self._aviso.setObjectName("chipAdvertencia")
        self._aviso.setWordWrap(True)
        self._aviso.hide()
        raiz.addWidget(self._aviso)

        botones = botonera("Guardar")
        botones.accepted.connect(self._guardar)
        botones.rejected.connect(self.reject)
        raiz.addWidget(botones)

        self._cargar_categorias()
        if not self.es_nuevo:
            self._rellenar()
        self.nombre.editingFinished.connect(self._buscar_duplicados)

    # ------------------------------------------------------------------ armado

    @staticmethod
    def _envolver(layout) -> QWidget:
        w = QWidget()
        w.setLayout(layout)
        layout.setContentsMargins(0, 0, 0, 0)
        return w

    def _fila_presentacion(self, nombre="", factor=1.0, precio=0, predet=False) -> None:
        r = self.tabla_pres.rowCount()
        self.tabla_pres.insertRow(r)
        self.tabla_pres.setItem(r, 0, QTableWidgetItem(nombre))
        spin_f = QDoubleSpinBox()
        spin_f.setRange(0.001, 100000)
        spin_f.setDecimals(2)
        spin_f.setValue(factor)
        self.tabla_pres.setCellWidget(r, 1, spin_f)
        spin_p = _spin_pesos()
        spin_p.setValue(int(precio))
        self.tabla_pres.setCellWidget(r, 2, spin_p)
        chk = QComboBox()
        chk.addItems(["No", "Sí"])
        chk.setCurrentIndex(1 if predet else 0)
        self.tabla_pres.setCellWidget(r, 3, chk)

    def _quitar_presentacion(self) -> None:
        r = self.tabla_pres.currentRow()
        if r >= 0:
            self.tabla_pres.removeRow(r)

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
            QMessageBox.warning(self, "Categoría", res.get("error", "No se pudo crear."))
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
        out = []
        for r in range(self.tabla_pres.rowCount()):
            nombre = (self.tabla_pres.item(r, 0).text() if self.tabla_pres.item(r, 0) else "").strip()
            if not nombre:
                continue
            out.append({
                "nombre": nombre,
                "factor": self.tabla_pres.cellWidget(r, 1).value(),
                "precio": self.tabla_pres.cellWidget(r, 2).value(),
                "es_predeterminada": self.tabla_pres.cellWidget(r, 3).currentIndex() == 1,
            })
        return out

    def _guardar(self) -> None:
        pc = ProductoController()
        pres = self._presentaciones()
        cat = self.categoria.currentData()
        barras = self.barras.text().strip() or None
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
            QMessageBox.warning(self, "No se pudo guardar", res.get("error", "Revisa los datos."))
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
            QMessageBox.warning(self, "No se registró", res.get("error", "Revisa los datos."))
            return
        self.accept()


class DialogoMovimientos(QDialog):
    """El libro de movimientos de un producto. Solo lectura."""

    def __init__(self, producto: dict, movimientos: list[dict], parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle(f"Movimientos · {producto['nombre']}")
        self.resize(640, 420)
        raiz = QVBoxLayout(self)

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
