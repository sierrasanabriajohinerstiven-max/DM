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
        raiz.setContentsMargins(20, 20, 20, 16)
        raiz.setSpacing(12)
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        raiz.addLayout(form)

        self.nombre = QLineEdit()
        form.addRow("Nombre completo*", self.nombre)

        self.tipo_doc = QComboBox()
        for cod, etiqueta in TIPOS_DOCUMENTO:
            self.tipo_doc.addItem(etiqueta, userData=cod)
        form.addRow("Tipo de documento", self.tipo_doc)

        self.documento = QLineEdit()
        form.addRow("Número de documento*", self.documento)

        self.telefono = QLineEdit()
        form.addRow("Teléfono*", self.telefono)

        self.correo = QLineEdit()
        self.correo.setPlaceholderText("opcional")
        form.addRow("Correo", self.correo)

        self.zona = QLineEdit()
        self.zona.setPlaceholderText("opcional — un barrio o sector")
        form.addRow("Zona", self.zona)

        self.es_tienda = QCheckBox("Es una tienda (me compra para revender)")
        raiz.addWidget(self.es_tienda)

        self.es_reparto = QCheckBox("Le llevo el pedido a domicilio")
        self.es_reparto.toggled.connect(self._toggle_direccion)
        raiz.addWidget(self.es_reparto)

        # ---- dirección (solo si es reparto) ----
        self._campos_dir = QWidget()
        dir_form = QFormLayout(self._campos_dir)
        dir_form.setContentsMargins(18, 4, 0, 4)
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

        if not self.es_nuevo:
            self._rellenar()

    def _toggle_direccion(self, on: bool) -> None:
        self._campos_dir.setVisible(on)
        self.adjustSize()

    def _rellenar(self) -> None:
        c = self.cliente
        self.nombre.setText(c["nombre"])
        i = self.tipo_doc.findData(c.get("tipo_documento", "CC"))
        if i >= 0:
            self.tipo_doc.setCurrentIndex(i)
        self.documento.setText(c["identificacion"])
        self.telefono.setText(c.get("telefono") or "")
        self.correo.setText(c.get("correo") or "")
        self.es_tienda.setChecked(bool(c.get("es_tienda")))
        self.es_reparto.setChecked(bool(c.get("es_reparto")))
        self.direccion.setText(c.get("direccion") or "")
        self.barrio.setText(c.get("barrio") or "")
        self.municipio.setText(c.get("municipio") or "")
        self.zona.setText(c.get("zona") or "")

    def _guardar(self) -> None:
        datos = {
            "tipo": "empresa" if self.tipo_doc.currentData() == "NIT" else "natural",
            "nombre": self.nombre.text().strip(),
            "tipo_documento": self.tipo_doc.currentData(),
            "identificacion": self.documento.text().strip(),
            "telefono": self.telefono.text().strip(),
            "correo": self.correo.text().strip() or None,
            "es_tienda": self.es_tienda.isChecked(),
            "es_reparto": self.es_reparto.isChecked(),
            "direccion": self.direccion.text().strip() or None,
            "barrio": self.barrio.text().strip() or None,
            "municipio": self.municipio.text().strip() or None,
            "zona": self.zona.text().strip() or None,
        }
        if not datos["nombre"] or not datos["identificacion"] or not datos["telefono"]:
            QMessageBox.warning(self, "Faltan datos",
                                "El nombre, el documento y el teléfono son obligatorios.")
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
