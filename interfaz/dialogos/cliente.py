"""Diálogos de Clientes: alta/edición y el historial de compras.

Para una tienda de barrio, de la mayoría de clientes solo hace falta el nombre y
el teléfono. Todo lo demás es opcional y solo aparece cuando hace falta:

  - los datos de tienda mayorista, al marcar "Es una tienda…";
  - la dirección, al marcar eso o "Le llevo el pedido a domicilio";
  - el documento y el correo, bajo "Más datos".
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget)

from controllers.cliente_controller import ClienteController
from interfaz import tema
from interfaz.dialogos.base import botonera, botonera_cerrar, franja_titulo
from interfaz.util import pesos
from interfaz.dialogos.mensaje import Mensaje

SIN_DOCUMENTO = "— Sin documento —"
TIPOS_DOCUMENTO = [
    ("CC", "Cédula de ciudadanía"),
    ("CE", "Cédula de extranjería"),
    ("TI", "Tarjeta de identidad"),
    ("PA", "Pasaporte"),
    ("NIT", "NIT (empresa)"),
]


def _seccion(titulo: str) -> QLabel:
    et = QLabel(titulo)
    et.setObjectName("seccionTitulo")
    et.setWordWrap(True)
    return et


class DialogoCliente(QDialog):
    def __init__(self, cliente: dict | None = None, parent: QWidget | None = None):
        super().__init__(parent)
        self.cliente = cliente
        self.es_nuevo = cliente is None
        self.setWindowTitle("Nuevo cliente" if self.es_nuevo else f"Editar · {cliente['nombre']}")
        self.setMinimumWidth(560)

        marco = QVBoxLayout(self)
        marco.setContentsMargins(0, 0, 0, 0)
        marco.setSpacing(0)
        marco.addWidget(franja_titulo('clientes', self.windowTitle(), True))

        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        lienzo = QWidget()
        area.setWidget(lienzo)
        marco.addWidget(area, 1)

        raiz = QVBoxLayout(lienzo)
        raiz.setContentsMargins(22, 20, 22, 8)
        raiz.setSpacing(12)

        # ---- lo obligatorio ----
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
        self.telefono.setPlaceholderText("celular o fijo")
        form.addRow("Teléfono*", self.telefono)

        ayuda = QLabel("Con eso basta para la mayoría. Lo de abajo es opcional.")
        ayuda.setObjectName("ayuda")
        ayuda.setWordWrap(True)
        raiz.addWidget(ayuda)

        # ---- es tienda mayorista ----
        self.es_tienda = QCheckBox("Es una tienda (me compra al por mayor para revender)")
        self.es_tienda.toggled.connect(self._refrescar_visibles)
        raiz.addWidget(self.es_tienda)

        self._caja_tienda = QFrame()
        self._caja_tienda.setObjectName("tarjeta")
        tf = QFormLayout(self._caja_tienda)
        tf.setContentsMargins(14, 12, 14, 12)
        tf.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        tf.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        tf.setHorizontalSpacing(14)
        tf.setVerticalSpacing(9)
        self.zona = QLineEdit()
        self.zona.setPlaceholderText("un barrio, vereda o sector — lo escribes a mano")
        tf.addRow("Zona", self.zona)
        self.representante = QLineEdit()
        self.representante.setPlaceholderText("quién atiende / con quién se habla")
        tf.addRow("Contacto", self.representante)
        self.telefono_alterno = QLineEdit()
        self.telefono_alterno.setPlaceholderText("opcional")
        tf.addRow("Otro teléfono", self.telefono_alterno)
        self.notas = QPlainTextEdit()
        self.notas.setPlaceholderText("«compra los martes», «plazo 30 días», «solo efectivo»…")
        self.notas.setMaximumHeight(64)
        tf.addRow("Notas", self.notas)
        raiz.addWidget(self._caja_tienda)

        # ---- reparto a domicilio ----
        self.es_reparto = QCheckBox("Le llevo el pedido (a la tienda o a la casa)")
        self.es_reparto.toggled.connect(self._refrescar_visibles)
        raiz.addWidget(self.es_reparto)

        # ---- dirección: aparece si es tienda O si es reparto ----
        self._caja_dir = QFrame()
        self._caja_dir.setObjectName("tarjeta")
        df = QFormLayout(self._caja_dir)
        df.setContentsMargins(14, 12, 14, 12)
        df.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        df.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        df.setHorizontalSpacing(14)
        df.setVerticalSpacing(9)
        self.direccion = QLineEdit()
        self.barrio = QLineEdit()
        self.municipio = QLineEdit()
        df.addRow("Dirección", self.direccion)
        df.addRow("Barrio", self.barrio)
        df.addRow("Municipio", self.municipio)
        raiz.addWidget(self._caja_dir)

        # ---- más datos (documento, correo) ----
        self._btn_mas = QPushButton("▸  Más datos (documento, correo)")
        self._btn_mas.setObjectName("enlace")
        self._btn_mas.setCheckable(True)
        self._btn_mas.toggled.connect(self._refrescar_visibles)
        raiz.addWidget(self._btn_mas, 0, Qt.AlignmentFlag.AlignLeft)

        self._caja_mas = QWidget()
        mf = QFormLayout(self._caja_mas)
        mf.setContentsMargins(0, 2, 0, 2)
        mf.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        mf.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.tipo_doc = QComboBox()
        self.tipo_doc.addItem(SIN_DOCUMENTO, userData=None)
        for cod, etiqueta in TIPOS_DOCUMENTO:
            self.tipo_doc.addItem(etiqueta, userData=cod)
        self.tipo_doc.currentIndexChanged.connect(self._refrescar_visibles)
        mf.addRow("Documento", self.tipo_doc)
        self.documento = QLineEdit()
        self.documento.setPlaceholderText("número de documento")
        mf.addRow("", self.documento)
        self.correo = QLineEdit()
        self.correo.setPlaceholderText("opcional")
        mf.addRow("Correo", self.correo)
        raiz.addWidget(self._caja_mas)
        raiz.addStretch(1)

        # ---- pie fijo ----
        linea = QFrame()
        linea.setFixedHeight(1)
        linea.setStyleSheet(f"background: {tema.BORDE};")
        marco.addWidget(linea)
        pie = QWidget()
        pl = QHBoxLayout(pie)
        pl.setContentsMargins(20, 10, 20, 12)
        botones = botonera("Guardar")
        botones.accepted.connect(self._guardar)
        botones.rejected.connect(self.reject)
        pl.addWidget(botones)
        marco.addWidget(pie)

        from PySide6.QtWidgets import QApplication
        pantalla = QApplication.primaryScreen()
        alto = 620
        if pantalla is not None:
            tope = int(pantalla.availableGeometry().height() * 0.9)
            self.setMaximumHeight(tope)
            alto = min(alto, tope)
        self.resize(600, alto)

        if not self.es_nuevo:
            self._rellenar()
        self._refrescar_visibles()

    # ------------------------------------------------------------------ toggles

    def _refrescar_visibles(self, *_a) -> None:
        self._caja_tienda.setVisible(self.es_tienda.isChecked())
        self._caja_dir.setVisible(self.es_tienda.isChecked() or self.es_reparto.isChecked())
        self._caja_mas.setVisible(self._btn_mas.isChecked())
        self._btn_mas.setText(("▾  " if self._btn_mas.isChecked() else "▸  ")
                              + "Más datos (documento, correo)")
        tiene_doc = self.tipo_doc.currentData() is not None
        self.documento.setVisible(tiene_doc)
        if not tiene_doc:
            self.documento.clear()

    def _rellenar(self) -> None:
        c = self.cliente
        self.nombre.setText(c["nombre"])
        self.telefono.setText(c.get("telefono") or "")
        self.correo.setText(c.get("correo") or "")
        self.representante.setText(c.get("representante") or "")
        self.telefono_alterno.setText(c.get("telefono_alterno") or "")
        self.notas.setPlainText(c.get("notas") or "")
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
        if c.get("tipo_documento") or c.get("correo"):
            self._btn_mas.setChecked(True)

    def _guardar(self) -> None:
        cod = self.tipo_doc.currentData()
        datos = {
            "tipo": "empresa" if cod == "NIT" else "natural",
            "nombre": self.nombre.text().strip(),
            "tipo_documento": cod,
            "identificacion": self.documento.text().strip() if cod else "",
            "telefono": self.telefono.text().strip(),
            "telefono_alterno": self.telefono_alterno.text().strip() or None,
            "correo": self.correo.text().strip() or None,
            "representante": self.representante.text().strip() or None,
            "notas": self.notas.toPlainText().strip() or None,
            "es_tienda": self.es_tienda.isChecked(),
            "es_reparto": self.es_reparto.isChecked(),
            "zona": self.zona.text().strip() or None,
            "direccion": self.direccion.text().strip() or None,
            "barrio": self.barrio.text().strip() or None,
            "municipio": self.municipio.text().strip() or None,
        }
        if not datos["nombre"] or not datos["telefono"]:
            Mensaje.warning(self, "Faltan datos",
                                "El nombre y el teléfono son obligatorios. Lo demás es opcional.")
            return
        if cod and not datos["identificacion"]:
            Mensaje.warning(self, "Falta el número",
                                "Elegiste un tipo de documento: escribe el número, o pon «Sin documento».")
            return
        if datos["es_reparto"] and not datos["direccion"]:
            Mensaje.warning(self, "Falta la dirección",
                                "Marcaste que le llevas el pedido: escribe la dirección.")
            return

        cc = ClienteController()
        res = (cc.crear(datos) if self.es_nuevo
               else cc.editar(self.cliente["id"], datos))
        if not res.get("ok"):
            Mensaje.warning(self, "No se pudo guardar", res.get("error", "Revisa los datos."))
            return
        self.accept()


class DialogoHistorialCliente(QDialog):
    """Todo lo que un cliente le ha comprado a la tienda. Solo lectura."""

    def __init__(self, cliente: dict, compras: list[dict], parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle(f"Compras de {cliente['nombre']}")
        self.resize(560, 460)
        raiz = QVBoxLayout(self)
        raiz.addWidget(franja_titulo('clientes', self.windowTitle(), False))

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
