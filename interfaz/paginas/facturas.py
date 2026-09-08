"""Facturas — el libro de todos los recibos (ventas y abonos).

Comparten una sola numeración. Se pueden volver a ver, reimprimir o exportar a
PDF, de a uno o un rango entero a una carpeta.
"""

from __future__ import annotations

import os

from PySide6.QtCore import QDate
from PySide6.QtWidgets import (
    QButtonGroup,
    QDateEdit,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressDialog,
    QPushButton,
)

from controllers.recibo_controller import ReciboController
from interfaz import iconos, tema
from interfaz.paginas.base import PaginaBase
from interfaz.util import pesos
from interfaz.widgets.barra_acciones import BarraAcciones
from interfaz.widgets.tabla import Columna, TablaLista


class PaginaFacturas(PaginaBase):
    titulo = "Facturas"
    proposito = ("El libro de todos los recibos: las ventas y los abonos, con la "
                 "misma numeración. Puedes volver a imprimirlos o guardarlos en PDF.")

    def __init__(self, servicio):
        super().__init__(servicio)
        self._motor = None
        self._lote = None  # estado de una exportación en curso

        # ---- filtros ----
        barra = QHBoxLayout()
        self._tipo = "todos"
        g = QButtonGroup(self)
        for clave, texto in [("todos", "Todo"), ("venta", "Ventas"), ("abono_cliente", "Abonos")]:
            b = QPushButton(texto)
            b.setCheckable(True)
            b.setChecked(clave == "todos")
            b.clicked.connect(lambda _=False, k=clave: self._set_tipo(k))
            g.addButton(b)
            barra.addWidget(b)
        barra.addSpacing(16)
        barra.addWidget(QLabel("Desde"))
        self._desde = QDateEdit(QDate.currentDate().addMonths(-1))
        self._desde.setCalendarPopup(True)
        self._desde.dateChanged.connect(lambda _: self.refrescar())
        barra.addWidget(self._desde)
        barra.addWidget(QLabel("hasta"))
        self._hasta = QDateEdit(QDate.currentDate())
        self._hasta.setCalendarPopup(True)
        self._hasta.dateChanged.connect(lambda _: self.refrescar())
        barra.addWidget(self._hasta)
        barra.addStretch(1)
        self._btn_lista = QPushButton("  Imprimir la lista")
        self._btn_lista.setIcon(iconos.icono("facturas", tema.TEXTO, 16))
        self._btn_lista.setToolTip("Imprime el libro de recibos del rango elegido (con vista previa)")
        self._btn_lista.clicked.connect(self._imprimir_lista)
        barra.addWidget(self._btn_lista)
        self._btn_exportar = QPushButton("Cada recibo → PDF…")
        self._btn_exportar.setToolTip("Guarda un PDF por cada recibo, todos en una carpeta")
        self._btn_exportar.clicked.connect(self._exportar_lote)
        barra.addWidget(self._btn_exportar)
        self.contenido.addLayout(barra)

        # ---- tabla ----
        self.tabla = TablaLista(
            [
                Columna("Número", "numero", ancho=95),
                Columna("Fecha", "fecha", ancho=115),
                Columna("Tipo", "tipo_etiqueta", ancho=90),
                Columna("Cliente", "contraparte", estirar=True),
                Columna("Total", "total", formato=pesos, alinear_derecha=True, ancho=120,
                        orden=lambda f: f.get("total") or 0),
                Columna("Pendiente", "pendiente", ancho=120,
                        formato=lambda v: pesos(v) if v else "", alinear_derecha=True,
                        orden=lambda f: f.get("pendiente") or 0),
            ],
            placeholder="Busca por número o por cliente…",
            buscar_en=("numero", "contraparte"),
            vacio="No hay recibos en ese rango de fechas.",
            id_tabla="facturas",
        )
        ayuda = QLabel("Toca un recibo para verlo, imprimirlo o guardarlo en PDF. "
                       "(También: doble clic para abrirlo.)")
        ayuda.setObjectName("ayuda")
        self.contenido.addWidget(ayuda)

        acciones = [
            ("Ver el recibo (y desde ahí imprimir o guardar)", lambda f: self._documento(f, imprimir=False)),
            ("Imprimir sin ver", lambda f: self._documento(f, imprimir=True)),
        ]
        self.tabla.con_acciones(acciones)
        self.tabla.con_resumen(
            lambda filas: f"{pesos(sum(f['total'] for f in filas))} facturado"
            + (f"  ·  {pesos(sum(f['pendiente'] for f in filas))} sin cobrar"
               if any(f['pendiente'] for f in filas) else ""))
        self.tabla.seleccion.connect(self._al_seleccionar)
        self.tabla.elegida.connect(lambda f: self._documento(f, imprimir=False))
        self.agregar(self.tabla, estirar=1)

        self._barra = BarraAcciones(acciones, etiqueta=lambda f: f"Recibo {f['numero']} · {f['contraparte']}")
        self.contenido.addWidget(self._barra)

    def _al_seleccionar(self, fila) -> None:
        self._barra.mostrar_para(fila)

    def _imprimir_lista(self) -> None:
        from interfaz.impresion import previsualizar_facturas
        previsualizar_facturas(
            self, list(self.tabla._todo),
            self._desde.date().toString("dd/MM/yyyy"),
            self._hasta.date().toString("dd/MM/yyyy"),
        )

    # ------------------------------------------------------------------ datos

    def _set_tipo(self, clave: str) -> None:
        self._tipo = clave
        self.refrescar()

    def _filtros(self) -> dict:
        f = {
            "desde": self._desde.date().toString("yyyy-MM-dd"),
            "hasta": self._hasta.date().toString("yyyy-MM-dd"),
        }
        if self._tipo != "todos":
            f["tipo"] = self._tipo
        return f

    def refrescar(self) -> None:
        self.servicio.ejecutar(
            ReciboController().listar, self._filtros(),
            al_terminar=self.tabla.cargar,
            al_fallar=lambda m: QMessageBox.warning(self, "Facturas", m),
        )

    # ------------------------------------------------------------------ motor

    def _asegurar_motor(self):
        if self._motor is None:
            from facturas.impresora import MotorFacturas
            self._motor = MotorFacturas(self)
        return self._motor

    def _documento(self, fila: dict | None, *, imprimir: bool) -> None:
        if not fila:
            return
        self.servicio.ejecutar(
            ReciboController().datos_impresion, fila["numero_crudo"],
            al_terminar=lambda d: self._con_documento(d, fila, imprimir),
            al_fallar=lambda m: QMessageBox.warning(self, "Recibo", m),
        )

    def _con_documento(self, datos: dict, fila: dict, imprimir: bool) -> None:
        if not datos.get("ok"):
            QMessageBox.warning(self, "Recibo",
                                datos.get("error", "Este recibo no tiene detalle "
                                          "(su venta fue borrada)."))
            return
        motor = self._asegurar_motor()
        if imprimir:
            motor.imprimir(datos, ventana_padre=self)
            return

        # vista previa: se genera a un PDF temporal y se muestra en pantalla
        import tempfile
        temporal = os.path.join(tempfile.gettempdir(),
                                f"DM_{fila['tipo_etiqueta']}_{fila['numero']}.pdf")
        motor.exportar_pdf(
            datos, temporal,
            al_terminar=lambda r: self._previa(r, datos),
            al_fallar=lambda m: QMessageBox.warning(self, "PDF", m),
        )

    def _previa(self, ruta_pdf: str, datos: dict) -> None:
        from interfaz.impresion import VistaPreviaPdf
        motor = self._asegurar_motor()
        VistaPreviaPdf(
            ruta_pdf, "Vista previa del recibo",
            al_imprimir=lambda: motor.imprimir(datos, ventana_padre=self),
            parent=self,
        ).exec()

    # ------------------------------------------------------------------ lote

    def _exportar_lote(self) -> None:
        recibos = list(self.tabla._todo)  # los que están a la vista, con el filtro puesto
        if not recibos:
            QMessageBox.information(self, "Exportar", "No hay recibos en ese rango.")
            return
        carpeta = QFileDialog.getExistingDirectory(self, "Elige la carpeta para los PDF")
        if not carpeta:
            return

        prog = QProgressDialog("Generando PDF…", "Cancelar", 0, len(recibos), self)
        prog.setWindowTitle("Exportando")
        prog.setCancelButtonText("Cancelar")
        prog.setMinimumDuration(0)
        motor = self._asegurar_motor()
        estado = {"i": 0, "fallos": 0}

        def siguiente():
            if prog.wasCanceled() or estado["i"] >= len(recibos):
                prog.close()
                QMessageBox.information(
                    self, "Exportación terminada",
                    f"{estado['i'] - estado['fallos']} PDF en:\n{carpeta}"
                    + (f"\n({estado['fallos']} sin detalle, se saltaron)" if estado["fallos"] else ""))
                return
            r = recibos[estado["i"]]
            prog.setValue(estado["i"])
            self.servicio.ejecutar(
                ReciboController().datos_impresion, r["numero_crudo"],
                al_terminar=lambda d: _con(d, r),
                al_fallar=lambda _m: _saltar(),
            )

        def _con(datos, r):
            if not datos.get("ok"):
                _saltar()
                return
            ruta = os.path.join(carpeta, f"{r['tipo_etiqueta']}_{r['numero']}.pdf")
            motor.exportar_pdf(datos, ruta, al_terminar=lambda _r: _avanzar(),
                               al_fallar=lambda _m: _saltar())

        def _saltar():
            estado["fallos"] += 1
            _avanzar()

        def _avanzar():
            estado["i"] += 1
            siguiente()

        siguiente()
