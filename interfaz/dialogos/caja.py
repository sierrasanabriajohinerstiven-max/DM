"""Diálogo para anotar (o corregir) una entrada o salida de plata en la libreta
de caja."""

from __future__ import annotations

from datetime import date, datetime

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QDialog,
    QFormLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QVBoxLayout,
    QWidget,
)

from controllers.caja_controller import CajaController
from interfaz.dialogos.base import botonera
from interfaz.widgets.campos import SpinPesos

CATEGORIAS_SUGERIDAS = [
    "", "Ganancia", "Mercado / surtido", "Servicios (luz, agua…)", "Arriendo",
    "Sueldo / ayuda", "Préstamo", "Pago de préstamo", "Transporte", "Otro",
]


class DialogoApunte(QDialog):
    """`tipo` = 'entra' o 'sale'. Si `apunte` viene, es edición."""

    def __init__(self, tipo: str, apunte: dict | None = None, parent: QWidget | None = None):
        super().__init__(parent)
        self.tipo = apunte["tipo"] if apunte else tipo
        self.apunte = apunte
        entra = self.tipo == "entra"
        titulo = ("Editar apunte" if apunte
                  else ("Entró plata" if entra else "Salió plata"))
        self.setWindowTitle(titulo)
        self.setMinimumWidth(420)

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(22, 20, 22, 16)
        raiz.setSpacing(12)

        enc = QLabel("Anota plata que ENTRÓ (una ganancia, un pago que te hicieron…)."
                     if entra else
                     "Anota plata que SALIÓ (un gasto, un pago que hiciste…).")
        enc.setObjectName("ayuda")
        enc.setWordWrap(True)
        raiz.addWidget(enc)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(10)
        raiz.addLayout(form)

        self.concepto = QLineEdit()
        self.concepto.setPlaceholderText(
            "de dónde vino" if entra else "en qué se fue")
        form.addRow("¿De qué es?*", self.concepto)

        self.monto = SpinPesos(paso=1000)
        self.monto.setMinimumHeight(38)
        self.monto.setStyleSheet("font-size: 13pt;")
        form.addRow("¿Cuánto?*", self.monto)

        self.categoria = QComboBox()
        self.categoria.setEditable(True)
        self.categoria.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.categoria.addItems(CATEGORIAS_SUGERIDAS)
        form.addRow("Categoría", self.categoria)

        self.fecha = QDateEdit()
        self.fecha.setCalendarPopup(True)
        self.fecha.setDisplayFormat("dd/MM/yyyy")
        self.fecha.setDate(QDate.currentDate())
        self.fecha.setMaximumDate(QDate.currentDate())
        form.addRow("Fecha", self.fecha)

        botones = botonera("Guardar")
        botones.accepted.connect(self._guardar)
        botones.rejected.connect(self.reject)
        raiz.addWidget(botones)

        if apunte:
            self._rellenar()

    def _rellenar(self) -> None:
        a = self.apunte
        self.concepto.setText(a["concepto"])
        self.monto.setValue(int(round(a["monto"])))
        self.categoria.setCurrentText(a.get("categoria") or "")
        try:
            f = datetime.fromisoformat(a["fecha_iso"]).date()
            self.fecha.setDate(QDate(f.year, f.month, f.day))
        except (ValueError, KeyError):
            pass

    def _guardar(self) -> None:
        cc = CajaController()
        f = self.fecha.date()
        fecha_iso = datetime.combine(
            date(f.year(), f.month(), f.day()), datetime.now().time()).isoformat()
        args = (self.tipo, float(self.monto.value()), self.concepto.text(),
                self.categoria.currentText(), fecha_iso)
        res = (cc.editar(self.apunte["id"], *args) if self.apunte
               else cc.registrar(*args))
        if not res.get("ok"):
            QMessageBox.warning(self, "No se pudo guardar", res.get("error", "Revisa los datos."))
            return
        self.accept()
