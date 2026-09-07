"""Diálogos de Clientes: alta/edición y el historial de compras.

Para una tienda de barrio, la mayoría de clientes son "de mostrador" y solo hace
falta el nombre y el teléfono. Los datos de dirección solo aparecen si se marca
que se le lleva el pedido a domicilio. (Plan §8.4: pedir lo mínimo, y explicar.)
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QVBoxLayout,
    QWidget,
)

from controllers.cliente_controller import ClienteController
from interfaz.dialogos.base import botonera, botonera_cerrar
from interfaz.util import pesos

SIN_DOCUMENTO = "— Sin documento —"
TIPOS_DOCUMENTO = [
    ("CC", "Cédula de ciudadanía"),
    ("CE", "Cédula de extranjería"),
    ("TI", "Tarjeta de identidad"),
    ("PA", "Pasaporte"),
    ("NIT", "NIT (empresa)"),
]


class DialogoCliente(QDialog):
    def __init__(self, cliente: dict | None = None, parent: QWidget | None = None):
        super().__init__(parent)
        self.cliente = cliente
        self.es_nuevo = cliente is None
        self.setWindowTitle("Nuevo cliente" if self.es_nuevo else f"Editar · {cliente['nombre']}")
        self.setMinimumWidth(540)

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(22, 22, 22, 18)
        raiz.setSpacing(14)
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(10)
        raiz.addLayout(form)

        self.nombre = QLineEdit()
        self.nombre.setPlaceholderText("nombre y apellido, o el de la tienda")
        form.addRow("Nombre*", self.nombre)

        self.telefono = QLineEdit()
        form.addRow("Teléfono*", self.telefono)

        self.correo = QLineEdit()
        self.correo.setPlaceholderText("opcional")
        form.addRow("Correo", self.correo)

        # ---- documento: opcional ----
        self.tipo_doc = QComboBox()
        self.tipo_doc.addItem(SIN_DOCUMENTO, userData=None)
        for cod, etiqueta in TIPOS_DOCUMENTO:
            self.tipo_doc.addItem(etiqueta, userData=cod)
        self.tipo_doc.currentIndexChanged.connect(self._toggle_documento)
        form.addRow("Documento", self.tipo_doc)

        self.documento = QLineEdit()
        self.documento.setPlaceholderText("número de documento")
        self._fila_doc = self.documento
        form.addRow("", self.documento)

        # ---- es tienda -> zona ----
        self.es_tienda = QCheckBox("Es una tienda (me compra al por mayor para revender)")
        self.es_tienda.toggled.connect(self._toggle_zona)
        raiz.addWidget(self.es_tienda)

        self._caja_zona = QWidget()
        zlay = QFormLayout(self._caja_zona)
        zlay.setContentsMargins(24, 2, 0, 2)
        zlay.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        zlay.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.zona = QLineEdit()
        self.zona.setPlaceholderText("un barrio, vereda o sector — lo escribes a mano")
        zlay.addRow("Zona", self.zona)
        raiz.addWidget(self._caja_zona)
        self._caja_zona.hide()

        # ---- reparto -> dirección ----
        self.es_reparto = QCheckBox("Le llevo el pedido a domicilio")
        self.es_reparto.toggled.connect(self._toggle_direccion)
        raiz.addWidget(self.es_reparto)

        self._campos_dir = QWidget()
        dir_form = QFormLayout(self._campos_dir)
        dir_form.setContentsMargins(24, 2, 0, 2)
        dir_form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        dir_form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.direccion = QLineEdit()
        self.barrio = QLineEdit()
        self.municipio = QLineEdit()
        dir_form.addRow("Dirección", self.direccion)
        dir_form.addRow("Barrio", self.barrio)
        dir_form.addRow("Municipio", self.municipio)
        raiz.addWidget(self._campos_dir)
        self._campos_dir.hide()

        botones = botonera("Guardar")
        botones.accepted.connect(self._guardar)
        botones.rejected.connect(self.reject)
        raiz.addWidget(botones)

        self._toggle_documento()
        if not self.es_nuevo:
            self._rellenar()

    # ------------------------------------------------------------------ toggles

    def _toggle_documento(self) -> None:
        tiene = self.tipo_doc.currentData() is not None
        self.documento.setVisible(tiene)
        if not tiene:
            self.documento.clear()

    def _toggle_zona(self, on: bool) -> None:
        self._caja_zona.setVisible(on)
        self.adjustSize()

    def _toggle_direccion(self, on: bool) -> None:
        self._campos_dir.setVisible(on)
        self.adjustSize()

    def _rellenar(self) -> None:
        c = self.cliente
        self.nombre.setText(c["nombre"])
        self.telefono.setText(c.get("telefono") or "")
        self.correo.setText(c.get("correo") or "")
        cod = c.get("tipo_documento") or None
        i = self.tipo_doc.findData(cod) if cod else 0
        self.tipo_doc.setCurrentIndex(max(0, i))
        self.documento.setText(c.get("identificacion") or "")
        self.es_tienda.setChecked(bool(c.get("es_tienda")))
        self.es_reparto.setChecked(bool(c.get("es_reparto")))
        self.zona.setText(c.get("zona") or "")
        self.direccion.setText(c.get("direccion") or "")
        self.barrio.setText(c.get("barrio") or "")
        self.municipio.setText(c.get("municipio") or "")

    def _guardar(self) -> None:
        cod = self.tipo_doc.currentData()
        datos = {
            "tipo": "empresa" if cod == "NIT" else "natural",
            "nombre": self.nombre.text().strip(),
            "tipo_documento": cod,
            "identificacion": self.documento.text().strip() if cod else "",
            "telefono": self.telefono.text().strip(),
            "correo": self.correo.text().strip() or None,
            "es_tienda": self.es_tienda.isChecked(),
            "es_reparto": self.es_reparto.isChecked(),
            "zona": self.zona.text().strip() or None,
            "direccion": self.direccion.text().strip() or None,
            "barrio": self.barrio.text().strip() or None,
            "municipio": self.municipio.text().strip() or None,
        }
        if not datos["nombre"] or not datos["telefono"]:
            QMessageBox.warning(self, "Faltan datos",
                                "El nombre y el teléfono son obligatorios. El documento es opcional.")
            return
        if cod and not datos["identificacion"]:
            QMessageBox.warning(self, "Falta el número",
                                "Elegiste un tipo de documento: escribe el número, o pon «Sin documento».")
            return
        if datos["es_reparto"] and not datos["direccion"]:
            QMessageBox.warning(self, "Falta la dirección",
                                "Marcaste que le llevas el pedido: escribe la dirección.")
            return

        cc = ClienteController()
        res = (cc.crear(datos) if self.es_nuevo
               else cc.editar(self.cliente["id"], datos))
        if not res.get("ok"):
            QMessageBox.warning(self, "No se pudo guardar", res.get("error", "Revisa los datos."))
            return
        self.accept()


class DialogoHistorialCliente(QDialog):
    """Todo lo que un cliente le ha comprado a la tienda. Solo lectura."""

    def __init__(self, cliente: dict, compras: list[dict], parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle(f"Compras de {cliente['nombre']}")
        self.resize(560, 460)
        raiz = QVBoxLayout(self)

        if not compras:
            raiz.addWidget(QLabel(f"{cliente['nombre']} todavía no te ha comprado nada."))
        else:
            total = sum(v["total"] for v in compras)
            enc = QLabel(f"{len(compras)} compras · {pesos(total)} en total")
            enc.setObjectName("subtitulo")
            raiz.addWidget(enc)

            from PySide6.QtWidgets import QTableWidget, QTableWidgetItem, QHeaderView
            tabla = QTableWidget(len(compras), 4)
            tabla.setHorizontalHeaderLabels(["Factura", "Fecha", "Pago", "Total"])
            tabla.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
            tabla.verticalHeader().setVisible(False)
            tabla.setEditTriggers(tabla.EditTrigger.NoEditTriggers)
            for r, v in enumerate(compras):
                celdas = [v["consecutivo"], v["fecha"],
                          "Fiado" if v["tipo_pago"] == "credito" else "Contado",
                          pesos(v["total"])]
                for c, txt in enumerate(celdas):
                    tabla.setItem(r, c, QTableWidgetItem(str(txt)))
            raiz.addWidget(tabla)

        cerrar = botonera_cerrar()
        cerrar.rejected.connect(self.reject)
        raiz.addWidget(cerrar)
