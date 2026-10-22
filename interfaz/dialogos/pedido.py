"""Diálogo para anotar (o corregir) un pedido en la libreta."""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QRadioButton,
    QVBoxLayout,
    QWidget)

from controllers.pedido_controller import PedidoController
from interfaz.widgets.campos import FechaEdit
from interfaz.dialogos.mensaje import Mensaje
from interfaz.dialogos.base import franja_titulo


class DialogoPedido(QDialog):
    def __init__(self, pedido: dict | None = None, parent: QWidget | None = None):
        super().__init__(parent)
        self.pedido = pedido
        self.setWindowTitle("Editar pedido" if pedido else "Nuevo pedido")
        self.setMinimumWidth(460)

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(22, 20, 22, 16)
        raiz.setSpacing(12)
        raiz.addWidget(franja_titulo('pedidos', self.windowTitle(), False))

        # ---- tipo ----
        raiz.addWidget(QLabel("¿Qué pedido es?"))
        fila_tipo = QHBoxLayout()
        self._grupo = QButtonGroup(self)
        self._r_negocio = QRadioButton("Para surtir el negocio")
        self._r_tienda = QRadioButton("De una tienda mayorista")
        self._r_negocio.setChecked(True)
        for r in (self._r_negocio, self._r_tienda):
            self._grupo.addButton(r)
            fila_tipo.addWidget(r)
        fila_tipo.addStretch(1)
        raiz.addLayout(fila_tipo)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(10)
        raiz.addLayout(form)

        self.para_quien = QLineEdit()
        self._actualizar_placeholder()
        self._r_negocio.toggled.connect(self._actualizar_placeholder)
        form.addRow("¿A quién?*", self.para_quien)

        self.detalle = QPlainTextEdit()
        self.detalle.setPlaceholderText(
            "La lista, como en el cuaderno:\n"
            "2 canastillas de gaseosa\n1 bulto de arroz\n6 panelas…")
        self.detalle.setMinimumHeight(120)
        form.addRow("¿Qué lleva?*", self.detalle)

        fila_fecha = QHBoxLayout()
        self.con_fecha = QCheckBox("Para una fecha")
        self.con_fecha.toggled.connect(lambda on: self.fecha.setEnabled(on))
        fila_fecha.addWidget(self.con_fecha)
        self.fecha = FechaEdit()
        self.fecha.setEnabled(False)
        fila_fecha.addWidget(self.fecha)
        fila_fecha.addStretch(1)
        form.addRow("¿Para cuándo?", self._envolver(fila_fecha))

        self.notas = QLineEdit()
        self.notas.setPlaceholderText("opcional")
        form.addRow("Nota", self.notas)

        from interfaz.dialogos.base import botonera
        botones = botonera("Guardar")
        botones.accepted.connect(self._guardar)
        botones.rejected.connect(self.reject)
        raiz.addWidget(botones)

        if pedido:
            self._rellenar()

    @staticmethod
    def _envolver(layout) -> QWidget:
        w = QWidget()
        w.setLayout(layout)
        layout.setContentsMargins(0, 0, 0, 0)
        return w

    def _actualizar_placeholder(self, *_a) -> None:
        self.para_quien.setPlaceholderText(
            "el proveedor / la mayorista" if self._r_negocio.isChecked()
            else "el nombre de la tienda")

    def _rellenar(self) -> None:
        p = self.pedido
        (self._r_negocio if p["tipo"] == "negocio" else self._r_tienda).setChecked(True)
        self.para_quien.setText(p["para_quien"])
        self.detalle.setPlainText(p["detalle"])
        self.notas.setText(p.get("notas") or "")
        if p.get("fecha_limite"):
            self.con_fecha.setChecked(True)
            f = date.fromisoformat(p["fecha_limite"])
            self.fecha.setDate(QDate(f.year, f.month, f.day))

    def _guardar(self) -> None:
        pc = PedidoController()
        tipo = "negocio" if self._r_negocio.isChecked() else "tienda"
        f = self.fecha.date()
        fecha_iso = (date(f.year(), f.month(), f.day()).isoformat()
                     if self.con_fecha.isChecked() else None)
        args = (tipo, self.para_quien.text(), self.detalle.toPlainText(),
                fecha_iso, self.notas.text())
        res = (pc.editar(self.pedido["id"], *args) if self.pedido
               else pc.crear(*args))
        if not res.get("ok"):
            Mensaje.warning(self, "No se pudo guardar", res.get("error", "Revisa los datos."))
            return
        self.accept()
