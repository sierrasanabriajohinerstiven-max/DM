"""Fiado — lo que te deben y el registro de cuando te pagan.

Lista de quién debe cuánto; al abrir un cliente se ven sus facturas pendientes
y se registra el abono contra una de ellas. A quien tiene plazos vencidos, la
pantalla Vender no lo deja fiar (eso lo corta el controller).
"""

from __future__ import annotations

from PySide6.QtWidgets import QLabel, QMessageBox

from controllers.deuda_controller import DeudaController
from interfaz import tema
from interfaz.dialogos.fiado import DialogoFiadoCliente
from interfaz.paginas.base import PaginaBase
from interfaz.util import pesos
from interfaz.widgets.tabla import Columna, TablaLista


def _cargar_deudores() -> list[dict]:
    from controllers.configuracion_controller import dias_plazo_fiado
    from database.db import SessionLocal
    from utils.bloqueo_clientes import clientes_bloqueados

    with SessionLocal() as session:
        bloqueados = clientes_bloqueados(session, dias_plazo_fiado(session))

    filas = []
    for d in DeudaController().listar_deudores():
        filas.append({**d, "bloqueado": d["id"] in bloqueados})
    return filas


class PaginaFiado(PaginaBase):
    titulo = "Fiado"
    proposito = ("Lo que te deben tus clientes y el registro de cuando te pagan. "
                 "Toca un cliente para ver sus facturas y registrar un abono.")

    def __init__(self, servicio):
        super().__init__(servicio)
        self._motor = None

        self.tabla = TablaLista(
            [
                Columna("Cliente", "nombre", estirar=True),
                Columna("Teléfono", "telefono"),
                Columna("Debe", "monto", formato=pesos, alinear_derecha=True),
                Columna("Estado", "bloqueado", ancho=170,
                        formato=lambda v: "Bloqueado por mora" if v else "",
                        color=lambda f: tema.PELIGRO if f.get("bloqueado") else None),
            ],
            placeholder="Busca un cliente…",
            buscar_en=("identificacion", "nombre"),
        )
        self.tabla.elegida.connect(self._abrir_cliente)
        self.agregar(self.tabla, estirar=1)

        self._resumen = QLabel("")
        self._resumen.setObjectName("subtitulo")
        self.contenido.addWidget(self._resumen)

    def refrescar(self) -> None:
        self.servicio.ejecutar(
            _cargar_deudores,
            al_terminar=self._datos,
            al_fallar=lambda m: QMessageBox.warning(self, "Fiado", m),
        )

    def _datos(self, filas: list[dict]) -> None:
        self.tabla.cargar(filas)
        total = sum(f["monto"] for f in filas)
        self._resumen.setText(
            f"{len(filas)} clientes te deben {pesos(total)} en total"
            if filas else "Nadie te debe nada ahora mismo."
        )

    def _asegurar_motor(self):
        if self._motor is None:
            from facturas.impresora import MotorFacturas
            self._motor = MotorFacturas(self)
        return self._motor

    def _abrir_cliente(self, fila: dict) -> None:
        dlg = DialogoFiadoCliente(
            self.servicio, fila, fila.get("bloqueado", False),
            self._asegurar_motor, self,
        )
        dlg.exec()
        if dlg.hubo_cambios:
            self.refrescar()
