"""Diálogos de Fiado: la cuenta de un cliente y el registro de un abono.

El abono se registra contra UNA venta concreta (un "grupo"). El controller lo
reparte entre las líneas de esa venta en orden y marca cada una como pagada
cuando se completa. El recibo de abono es un documento aparte (no es una
factura) y su número se asigna al imprimirlo.
"""

from __future__ import annotations

from datetime import date, datetime

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDoubleSpinBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from controllers.configuracion_controller import dias_plazo_fiado
from controllers.deuda_controller import DeudaController
from controllers.recibo_controller import ReciboController
from interfaz import tema
from interfaz.dialogos.base import DialogoBase, botonera, botonera_cerrar
from interfaz.util import pesos

MENSAJE_BLOQUEO = ("Bloqueado por mora: tiene plazos vencidos. No se le puede "
                   "fiar más hasta que abone lo que está vencido.")


def _vencida(fecha_str: str) -> bool:
    try:
        f = datetime.strptime(fecha_str, "%d/%m/%Y").date()
    except (ValueError, TypeError):
        return False
    return (date.today() - f).days > dias_plazo_fiado()


class DialogoAbono(QDialog):
    """'¿Cuánto te pagó?' — sirve para una factura concreta o para el total del
    cliente (abono rápido). Devuelve (monto, observación)."""

    def __init__(self, titulo: str, encabezado: str, pendiente: float,
                 parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle(titulo)
        self.setMinimumWidth(380)
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(22, 20, 22, 16)
        raiz.setSpacing(12)
        enc = QLabel(encabezado)
        enc.setWordWrap(True)
        enc.setStyleSheet("font-size: 12pt;")
        raiz.addWidget(enc)

        self.monto = QDoubleSpinBox()
        self.monto.setDecimals(0)
        self.monto.setRange(1, max(1, round(pendiente)))
        self.monto.setValue(max(1, round(pendiente)))
        self.monto.setPrefix("$ ")
        self.monto.setGroupSeparatorShown(True)
        self.monto.setMinimumHeight(38)
        self.monto.setStyleSheet("font-size: 13pt;")
        fila = QHBoxLayout()
        fila.addWidget(QLabel("¿Cuánto te pagó?"))
        fila.addWidget(self.monto, 1)
        raiz.addLayout(fila)

        b_todo = QPushButton(f"Pagó todo ({pesos(pendiente)})")
        b_todo.setObjectName("enlace")
        b_todo.clicked.connect(lambda: self.monto.setValue(max(1, round(pendiente))))
        raiz.addWidget(b_todo, 0, Qt.AlignmentFlag.AlignLeft)

        self.obs = QLineEdit()
        self.obs.setPlaceholderText("Nota (opcional): «abonó en efectivo», etc.")
        raiz.addWidget(self.obs)

        botones = botonera("Registrar abono")
        botones.accepted.connect(self.accept)
        botones.rejected.connect(self.reject)
        raiz.addWidget(botones)

    def valores(self) -> tuple[float, str]:
        return float(self.monto.value()), self.obs.text().strip()


class DialogoFiadoCliente(DialogoBase):
    def __init__(self, servicio, cliente: dict, bloqueado: bool,
                 motor_getter, parent: QWidget | None = None):
        super().__init__(parent)
        self.servicio = servicio
        self.cliente = cliente
        self.bloqueado = bloqueado
        self._motor_getter = motor_getter
        self.hubo_cambios = False

        self.setWindowTitle(f"Fiado de {cliente['nombre']}")
        self.setMinimumWidth(540)
        self.setMaximumHeight(680)

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(22, 20, 22, 16)
        raiz.setSpacing(12)
        self._enc = QLabel()
        self._enc.setObjectName("titulo")
        raiz.addWidget(self._enc)

        if bloqueado:
            b = QLabel(MENSAJE_BLOQUEO)
            b.setObjectName("chipPeligro")
            b.setWordWrap(True)
            raiz.addWidget(b)

        self._area = QScrollArea()
        self._area.setWidgetResizable(True)
        self._area.setFrameShape(QScrollArea.Shape.NoFrame)
        self._cont = QWidget()
        self._lista = QVBoxLayout(self._cont)
        self._lista.setContentsMargins(0, 0, 0, 0)
        self._lista.setSpacing(10)
        self._lista.addStretch(1)
        self._area.setWidget(self._cont)
        raiz.addWidget(self._area, 1)

        cerrar = botonera_cerrar()
        cerrar.rejected.connect(self.accept)
        raiz.addWidget(cerrar)

        self._recargar()

    # ------------------------------------------------------------------

    def _recargar(self) -> None:
        self.servicio.ejecutar(
            DeudaController().listar_deudas_por_cliente, self.cliente["id"],
            al_terminar=self.seguro(self._pintar),
            al_fallar=self.seguro(lambda m: QMessageBox.warning(self, "Fiado", m)),
        )

    def _pintar(self, grupos: list[dict]) -> None:
        while self._lista.count() > 1:
            item = self._lista.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        total = sum(g["monto"] for g in grupos)
        self._enc.setText(f"{self.cliente['nombre']} te debe {pesos(total)}")

        if not grupos:
            ok = QLabel("Ya no debe nada.")
            ok.setObjectName("chipExito")
            self._lista.insertWidget(0, ok)
            return

        for g in grupos:
            self._lista.insertWidget(self._lista.count() - 1, self._tarjeta_grupo(g))

        # el diálogo se ajusta a lo que hay (sin pasar del máximo)
        self._cont.adjustSize()
        alto = min(self.maximumHeight(), 170 + self._cont.sizeHint().height())
        self.resize(self.width() or 560, alto)

    def _tarjeta_grupo(self, g: dict) -> QWidget:
        tarjeta = QFrame()
        tarjeta.setObjectName("tarjeta")
        lay = QVBoxLayout(tarjeta)

        cab = QHBoxLayout()
        titulo = QLabel(f"Factura {g['numero'] or '—'} · {g['fecha']}")
        titulo.setStyleSheet("font-weight: 600;")
        cab.addWidget(titulo)
        if _vencida(g["fecha"]):
            chip = QLabel("vencida")
            chip.setObjectName("chipPeligro")
            cab.addWidget(chip)
        cab.addStretch(1)
        cab.addWidget(QLabel(pesos(g["monto"])))
        lay.addLayout(cab)

        for p in g["productos"]:
            fila = QLabel(f"    •  {p['nombre']}  ({p['cantidad']:g})")
            fila.setStyleSheet(f"color: {tema.TEXTO_SUAVE};")
            lay.addWidget(fila)

        btn = QPushButton("Registrar abono")
        btn.setObjectName("primario")
        btn.clicked.connect(lambda: self._abonar(g))
        lay.addWidget(btn, 0, Qt.AlignmentFlag.AlignRight)
        return tarjeta

    def _abonar(self, g: dict) -> None:
        dlg = DialogoAbono(
            f"Abono a la factura {g['numero'] or '—'}",
            f"La factura {g['numero'] or '—'} debe {pesos(g['monto'])}.",
            g["monto"], self)
        if not dlg.exec():
            return
        monto, obs = dlg.valores()
        self.servicio.ejecutar(
            DeudaController().registrar_abono,
            self.cliente["id"], g["id"], monto, obs,
            al_terminar=self.seguro(self._abono_hecho),
            al_fallar=self.seguro(lambda m: QMessageBox.warning(self, "Abono", m)),
        )

    def _abono_hecho(self, res: dict) -> None:
        if not res.get("ok"):
            QMessageBox.warning(self, "Abono", res.get("error", "No se pudo registrar."))
            return
        self.hubo_cambios = True
        abono_id = res["abono_id"]

        if QMessageBox.question(
            self, "Abono registrado",
            "El abono quedó registrado. ¿Quieres el recibo?",
        ) == QMessageBox.StandardButton.Yes:
            self._recibo(abono_id)
        self._recargar()

    def _recibo(self, abono_id: int) -> None:
        self.servicio.ejecutar(
            ReciboController().datos_abono_cliente, abono_id,
            al_terminar=self.seguro(self._con_recibo),
            al_fallar=self.seguro(lambda m: QMessageBox.warning(self, "Recibo", m)),
        )

    def _con_recibo(self, datos: dict) -> None:
        if not datos.get("ok"):
            QMessageBox.warning(self, "Recibo", datos.get("error", "No se pudo armar el recibo."))
            return
        from PySide6.QtWidgets import QFileDialog

        motor = self._motor_getter()
        caja = QMessageBox(self)
        caja.setWindowTitle("Recibo de abono")
        caja.setText(f"Recibo N.º {datos['consecutivo']}.")
        b_pdf = caja.addButton("Guardar PDF", QMessageBox.ButtonRole.AcceptRole)
        b_imp = caja.addButton("Imprimir", QMessageBox.ButtonRole.ActionRole)
        caja.addButton("Ahora no", QMessageBox.ButtonRole.RejectRole)
        caja.exec()
        if caja.clickedButton() is b_imp:
            motor.imprimir(datos, ventana_padre=self)
        elif caja.clickedButton() is b_pdf:
            ruta, _ = QFileDialog.getSaveFileName(
                self, "Guardar recibo", f"Recibo_{datos['consecutivo']}.pdf", "PDF (*.pdf)")
            if ruta:
                motor.exportar_pdf(
                    datos, ruta,
                    al_terminar=lambda r: QMessageBox.information(self, "Recibo", f"Guardado en:\n{r}"),
                    al_fallar=lambda m: QMessageBox.warning(self, "Recibo", m))
