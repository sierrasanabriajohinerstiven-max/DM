"""Fiado — lo que te deben y el registro de cuando te pagan.

Lista de quién debe cuánto. Al elegir un cliente aparece una barra con botones:
anotar un abono rápido (se reparte solo de la deuda más vieja a la más nueva) o
ver su cuenta factura por factura. A quien tiene plazos vencidos, la pantalla
Vender no lo deja fiar (eso lo corta el controller).
"""

from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QMessageBox, QPushButton

from controllers.deuda_controller import DeudaController
from interfaz import iconos, tema
from interfaz.dialogos.fiado import DialogoAbono, DialogoFiadoCliente
from interfaz.paginas.base import PaginaBase
from interfaz.util import pesos
from interfaz.widgets.barra_acciones import BarraAcciones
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
    proposito = ("Lo que te deben tus clientes. Elige uno y usa los botones: "
                 "«Abonó» para anotar un pago rápido, o «Ver cuenta» para el detalle.")

    def __init__(self, servicio):
        super().__init__(servicio)
        self._motor = None

        barra = QHBoxLayout()
        barra.addStretch(1)
        self._btn_lista = QPushButton("  Imprimir: quién te debe")
        self._btn_lista.setIcon(iconos.icono("facturas", tema.TEXTO, 16))
        self._btn_lista.setToolTip("La lista de deudores para revisar o pasar cobrando")
        self._btn_lista.clicked.connect(self._imprimir_lista)
        barra.addWidget(self._btn_lista)
        self.contenido.addLayout(barra)

        self.tabla = TablaLista(
            [
                Columna("Cliente", "nombre", estirar=True),
                Columna("Teléfono", "telefono", ancho=150),
                Columna("Debe", "monto", formato=pesos, alinear_derecha=True, ancho=130),
                Columna("Días sin pagar", "dias_atraso", alinear_derecha=True, ancho=130,
                        formato=lambda v: f"{v:g}" if v else "",
                        color=lambda f: tema.PELIGRO if f.get("bloqueado") else None),
                Columna("Estado", "bloqueado", ancho=170,
                        formato=lambda v: "Bloqueado por mora" if v else "al día",
                        color=lambda f: tema.PELIGRO if f.get("bloqueado") else tema.TEXTO_TENUE),
            ],
            placeholder="Busca un cliente por nombre o teléfono…",
            buscar_en=("telefono", "nombre"),
            vacio="Nadie te debe nada ahora mismo.",
            id_tabla="fiado",
        )
        acciones = [
            ("Abonó (anotar pago)", self._abono_rapido),
            ("Ver cuenta y abonar por factura", self._abrir_cliente),
        ]
        self.tabla.con_acciones(acciones)
        self.tabla.con_resumen(lambda filas: f"{pesos(sum(f['monto'] for f in filas))} en total")
        self.tabla.seleccion.connect(self._al_seleccionar)
        self.tabla.elegida.connect(self._abrir_cliente)
        self.agregar(self.tabla, estirar=1)

        self._barra = BarraAcciones(
            acciones, etiqueta=lambda f: f"{f['nombre']}  —  debe {pesos(f['monto'])}")
        self.contenido.addWidget(self._barra)

    def al_entrar(self) -> None:
        super().al_entrar()
        self.tabla.enfocar_busqueda()

    def refrescar(self) -> None:
        self.servicio.ejecutar(
            _cargar_deudores,
            al_terminar=self._datos,
            al_fallar=lambda m: QMessageBox.warning(self, "Fiado", m),
        )

    def _datos(self, filas: list[dict]) -> None:
        self.tabla.cargar(filas)

    def _al_seleccionar(self, fila) -> None:
        self._barra.mostrar_para(fila)

    def _imprimir_lista(self) -> None:
        from interfaz.impresion import previsualizar_deudores
        previsualizar_deudores(self, list(self.tabla._todo))

    def _asegurar_motor(self):
        if self._motor is None:
            from facturas.impresora import MotorFacturas
            self._motor = MotorFacturas(self)
        return self._motor

    # ------------------------------------------------------------------ acciones

    def _abono_rapido(self, fila: dict | None) -> None:
        if not fila:
            return
        dlg = DialogoAbono(
            f"Abono de {fila['nombre']}",
            f"{fila['nombre']} debe {pesos(fila['monto'])} en total. "
            "El pago se reparte solo, de la deuda más vieja a la más nueva.",
            fila["monto"], self)
        if not dlg.exec():
            return
        monto, obs = dlg.valores()
        self.servicio.ejecutar(
            DeudaController().registrar_abono_general,
            fila["id"], monto, obs,
            al_terminar=lambda res: self._abono_hecho(res, fila),
            al_fallar=lambda m: QMessageBox.warning(self, "Abono", m),
        )

    def _abono_hecho(self, res: dict, fila: dict) -> None:
        if not res.get("ok"):
            QMessageBox.warning(self, "Abono", res.get("error", "No se pudo registrar."))
            return
        self.window().avisar(f"Abono de {fila['nombre']} registrado.")
        if QMessageBox.question(
            self, "Abono registrado", "El abono quedó registrado. ¿Quieres el recibo?",
        ) == QMessageBox.StandardButton.Yes:
            self._recibo(res["abono_id"])
        self.refrescar()

    def _recibo(self, abono_id: int) -> None:
        from controllers.recibo_controller import ReciboController
        self.servicio.ejecutar(
            ReciboController().datos_abono_cliente, abono_id,
            al_terminar=self._con_recibo,
            al_fallar=lambda m: QMessageBox.warning(self, "Recibo", m),
        )

    def _con_recibo(self, datos: dict) -> None:
        if not datos.get("ok"):
            QMessageBox.warning(self, "Recibo", datos.get("error", "No se pudo armar el recibo."))
            return
        from PySide6.QtWidgets import QFileDialog
        motor = self._asegurar_motor()
        caja = QMessageBox(self)
        caja.setWindowTitle(f"Recibo N.º {datos['consecutivo']}")
        caja.setText("Abono registrado.")
        caja.setInformativeText("¿Necesitas el recibo?")
        b_no = caja.addButton("No, gracias", QMessageBox.ButtonRole.RejectRole)
        b_pdf = caja.addButton("Guardar PDF", QMessageBox.ButtonRole.AcceptRole)
        b_imp = caja.addButton("Imprimir", QMessageBox.ButtonRole.ActionRole)
        caja.setDefaultButton(b_no)
        caja.setEscapeButton(b_no)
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

    def _abrir_cliente(self, fila: dict) -> None:
        if not fila:
            return
        dlg = DialogoFiadoCliente(
            self.servicio, fila, fila.get("bloqueado", False),
            self._asegurar_motor, self,
        )
        dlg.exec()
        if dlg.hubo_cambios:
            self.window().avisar(f"Cuenta de {fila['nombre']} actualizada.")
            self.refrescar()
