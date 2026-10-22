"""Diálogo para devolver o anular una venta.

Se elige cuánto se devuelve de cada producto, se escribe el motivo y se ve, ANTES de
confirmar, qué pasa con el dinero: cuánto baja lo que el cliente debe y cuánto hay que
devolverle. Las reglas están en controllers/devolucion_controller.py (docs/devoluciones.md).
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDoubleSpinBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget)

from controllers.devolucion_controller import DevolucionController
from interfaz.dialogos.base import botonera, franja_titulo
from interfaz.util import pesos
from interfaz.dialogos.mensaje import Mensaje


class DialogoDevolucion(QDialog):
    """`venta_id` es la venta; `servicio` (opcional) corre las consultas en segundo
    plano como el resto de la aplicación; sin él se hacen en el momento (es lo que
    usan las pruebas)."""

    def __init__(self, venta_id: int, servicio=None, parent: QWidget | None = None):
        super().__init__(parent)
        self.venta_id = venta_id
        self.servicio = servicio
        self.resultado: dict | None = None      # lo que devolvió el controller al confirmar
        self._lineas: list[dict] = []
        self._spins: list[QDoubleSpinBox] = []
        self._deuda = 0.0
        self.setWindowTitle("Devolver o anular una venta")
        self.setMinimumWidth(640)

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(22, 20, 22, 16)
        raiz.setSpacing(12)
        raiz.addWidget(franja_titulo('facturas', self.windowTitle(), False))

        self._titulo = QLabel("Cargando…")
        self._titulo.setStyleSheet("font-weight: 600; font-size: 12pt;")
        raiz.addWidget(self._titulo)

        ayuda = QLabel(
            "Elige cuánto devuelve el cliente de cada producto. La factura original no se "
            "toca: queda como se emitió y esta devolución tendrá su propio número."
        )
        ayuda.setObjectName("ayuda")
        ayuda.setWordWrap(True)
        raiz.addWidget(ayuda)

        self._tabla = QTableWidget(0, 4)
        self._tabla.setHorizontalHeaderLabels(["Producto", "Vendido", "Ya devuelto", "Devuelve ahora"])
        self._tabla.verticalHeader().setVisible(False)
        self._tabla.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._tabla.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self._tabla.horizontalHeader().setStretchLastSection(False)
        self._tabla.setColumnWidth(0, 230)
        self._tabla.verticalHeader().setDefaultSectionSize(48)      # alto de sobra para el campo de cantidad
        for col in (1, 2):
            self._tabla.setColumnWidth(col, 105)
        self._tabla.setColumnWidth(3, 130)
        raiz.addWidget(self._tabla)

        fila = QHBoxLayout()
        self._todo = QPushButton("Devolver todo lo que falta")
        self._todo.clicked.connect(self._poner_todo)
        fila.addWidget(self._todo)
        fila.addStretch(1)
        raiz.addLayout(fila)

        self._motivo = QLineEdit()
        self._motivo.setPlaceholderText("Motivo (obligatorio): por qué se devuelve")
        self._motivo.setMaxLength(300)
        self._motivo.textChanged.connect(self._refrescar)
        raiz.addWidget(self._motivo)

        self._danado = QCheckBox("La mercancía llegó dañada: no vuelve al inventario")
        raiz.addWidget(self._danado)

        self._resumen = QLabel("")
        self._resumen.setWordWrap(True)
        raiz.addWidget(self._resumen)

        self._botones = botonera("Registrar la devolución")
        self._ok = self._botones.button(self._botones.StandardButton.Ok)
        self._botones.accepted.connect(self._confirmar)
        self._botones.rejected.connect(self.reject)
        raiz.addWidget(self._botones)
        self._ok.setEnabled(False)

        self._correr(DevolucionController().disponible, venta_id, al_terminar=self._cargar)

    # ------------------------------------------------------------------ ejecucion

    def _correr(self, fn, *args, al_terminar):
        if self.servicio is None:
            al_terminar(fn(*args))
        else:
            self.servicio.ejecutar(fn, *args, al_terminar=al_terminar,
                                   al_fallar=lambda m: Mensaje.warning(self, "Devolución", m))

    # ------------------------------------------------------------------ datos

    def _cargar(self, info: dict) -> None:
        if not info.get("ok"):
            Mensaje.warning(self, "Devolución", info.get("error", "No se pudo leer la venta."))
            self.reject()
            return
        v = info["venta"]
        self._deuda = float(info.get("deuda_pendiente", 0.0))
        estado = {"normal": "", "parcial": "  ·  ya se devolvió una parte", "anulada": "  ·  YA ESTÁ ANULADA"}
        self._titulo.setText(
            f"Factura N.º {v['consecutivo']:04d}  ·  {v['cliente']}  ·  {pesos(info['total'])}"
            + estado.get(info["estado"], ""))

        self._lineas = [ln for ln in info["lineas"]]
        self._tabla.setRowCount(len(self._lineas))
        self._spins = []
        for fila, ln in enumerate(self._lineas):
            nombre = ln["producto"] + (f"  ({ln['presentacion_nombre']})" if ln["presentacion_nombre"] else "")
            for col, texto in ((0, nombre), (1, f"{ln['cantidad']:g}"), (2, f"{ln['devuelto']:g}")):
                item = QTableWidgetItem(texto)
                if col:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self._tabla.setItem(fila, col, item)
            spin = QDoubleSpinBox()
            entero = float(ln["cantidad"]).is_integer()
            spin.setDecimals(0 if entero else 3)
            spin.setRange(0, ln["disponible"])
            spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
            spin.setEnabled(ln["disponible"] > 0)
            spin.setStyleSheet("padding: 2px 6px;")          # el relleno normal de un campo se come el número en una celda
            spin.valueChanged.connect(lambda _=0: self._refrescar())
            self._tabla.setCellWidget(fila, 3, spin)
            self._spins.append(spin)
        self._todo.setEnabled(any(ln["disponible"] > 0 for ln in self._lineas))
        self._refrescar()

    def _poner_todo(self) -> None:
        for spin, ln in zip(self._spins, self._lineas, strict=True):
            spin.setValue(ln["disponible"])

    def pedido(self) -> list[dict]:
        """Lo elegido, en el formato que espera el controller."""
        return [
            {"venta_detalle_id": ln["venta_detalle_id"], "cantidad": spin.value()}
            for spin, ln in zip(self._spins, self._lineas, strict=True) if spin.value() > 0
        ]

    def valor(self) -> float:
        return round(sum(spin.value() * ln["precio_unitario"] for spin, ln in zip(self._spins, self._lineas, strict=True)), 2)

    def _refrescar(self) -> None:
        valor = self.valor()
        a_deuda = min(valor, self._deuda)
        reembolso = valor - a_deuda
        if valor <= 0:
            self._resumen.setText("Elige al menos un producto para devolver.")
        else:
            partes = [f"Devuelve <b>{pesos(valor)}</b> a precio de factura."]
            if a_deuda > 0.005:
                partes.append(f"{pesos(a_deuda)} bajan lo que el cliente todavía debe de esta factura.")
            if reembolso > 0.005:
                partes.append(f"<b>{pesos(reembolso)}</b> hay que devolverle al cliente (DM lo anota; no mueve la caja).")
            self._resumen.setText("<br>".join(partes))
        self._ok.setEnabled(valor > 0 and bool(self._motivo.text().strip()))

    # ------------------------------------------------------------------ confirmar

    def _confirmar(self) -> None:
        pedido = self.pedido()
        if not pedido or not self._motivo.text().strip():
            return
        sigue = Mensaje.question(
            self, "Confirmar la devolución",
            f"Se va a registrar una devolución de {pesos(self.valor())}.\n\n"
            "No se puede deshacer. ¿Continuar?",
        )
        if sigue != Mensaje.StandardButton.Yes:
            return
        self._ok.setEnabled(False)       # contra el doble clic
        self._correr(
            lambda: DevolucionController().devolver(
                self.venta_id, pedido, self._motivo.text(), reingresa_stock=not self._danado.isChecked()),
            al_terminar=self._terminado,
        )

    def _terminado(self, res: dict) -> None:
        if not res.get("ok"):
            Mensaje.warning(self, "No se pudo registrar", res.get("error", "Revisa los datos."))
            self._ok.setEnabled(True)
            return
        self.resultado = res
        texto = [f"Devolución N.º {res['consecutivo']:04d} registrada por {pesos(res['valor'])}."]
        if res["aplicado_a_deuda"] > 0.005:
            texto.append(f"{pesos(res['aplicado_a_deuda'])} bajaron lo que el cliente debía.")
        if res["reembolso"] > 0.005:
            texto.append(f"Hay que devolverle {pesos(res['reembolso'])} al cliente.")
        Mensaje.information(self, "Listo", "\n".join(texto))
        self.accept()
