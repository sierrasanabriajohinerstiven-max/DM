"""Facturas — el libro de todos los recibos (ventas, abonos y devoluciones).

Comparten una sola numeración. Se pueden volver a ver, reimprimir o exportar a
PDF, de a uno o un rango entero a una carpeta.
"""

from __future__ import annotations

import os

from PySide6.QtCore import QDate
from PySide6.QtWidgets import (
    QButtonGroup,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QProgressDialog,
    QPushButton)

from interfaz.dialogos.devolucion import DialogoDevolucion
from interfaz.widgets.campos import FechaEdit

from controllers.recibo_controller import ReciboController
from interfaz import iconos
from interfaz.paginas.base import PaginaBase
from interfaz.util import pesos
from interfaz.widgets.barra_acciones import BarraAcciones
from interfaz.widgets.tabla import Columna, TablaLista
from interfaz.dialogos.mensaje import Mensaje


class PaginaFacturas(PaginaBase):
    icono = "facturas"
    titulo = "Facturas"
    proposito = ("El libro de todos los recibos: ventas, abonos y devoluciones, con la "
                 "misma numeración. Puedes volver a imprimirlos o guardarlos en PDF, y "
                 "devolver o anular una venta.")
    refresca_siempre = True   # siempre muestra datos al día

    def __init__(self, servicio):
        super().__init__(servicio)
        self._motor = None
        self._lote = None  # estado de una exportación en curso

        # ---- fila 1: filtros de tipo y de fecha ----
        filtros = QHBoxLayout()
        self._tipo = "todos"
        g = QButtonGroup(self)
        for clave, texto in [("todos", "Todo"), ("venta", "Ventas"), ("abono_cliente", "Abonos"),
                               ("devolucion", "Devoluciones")]:
            b = QPushButton(texto)
            b.setCheckable(True)
            b.setChecked(clave == "todos")
            b.clicked.connect(lambda _=False, k=clave: self._set_tipo(k))
            g.addButton(b)
            filtros.addWidget(b)
        filtros.addSpacing(16)
        filtros.addWidget(QLabel("Desde"))
        self._desde = FechaEdit(QDate.currentDate().addMonths(-1))
        self._desde.dateChanged.connect(lambda _: self.refrescar())
        filtros.addWidget(self._desde)
        filtros.addWidget(QLabel("hasta"))
        self._hasta = FechaEdit(QDate.currentDate())
        self._hasta.dateChanged.connect(lambda _: self.refrescar())
        filtros.addWidget(self._hasta)
        filtros.addStretch(1)
        self.contenido.addLayout(filtros)

        # ---- fila 2: acciones ----
        barra = QHBoxLayout()
        barra.addStretch(1)

        self._btn_imprimir = QPushButton("  Imprimir la lista")
        self._btn_imprimir.setObjectName("primario")
        self._btn_imprimir.setIcon(iconos.icono("imprimir", "#FFFFFF", 18))
        self._btn_imprimir.setToolTip("Ver en hoja carta el listado de recibos del "
                                      "rango y de ahí imprimirlo o guardarlo en PDF")
        self._btn_imprimir.clicked.connect(self._imprimir_lista)
        barra.addWidget(self._btn_imprimir)

        self._btn_exportar = QPushButton("Guardar cada recibo en PDF…")
        self._btn_exportar.setToolTip("Un PDF por recibo, todos en una carpeta")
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
            icono_vacio="facturas",
        )
        ayuda = QLabel("Doble clic en un recibo para verlo, imprimirlo o guardarlo "
                       "en PDF.  ·  «Imprimir la lista» arma el listado completo del rango.")
        ayuda.setObjectName("ayuda")
        self.contenido.addWidget(ayuda)

        acciones = [
            ("Ver el recibo (y desde ahí imprimir o guardar)", lambda f: self._documento(f, imprimir=False)),
            ("Imprimir sin ver", lambda f: self._documento(f, imprimir=True)),
            ("Devolver o anular…", self._devolver),
        ]
        self.tabla.con_acciones(acciones)
        self.tabla.con_resumen(self._texto_resumen)
        self.tabla.seleccion.connect(self._al_seleccionar)
        self.tabla.elegida.connect(lambda f: self._documento(f, imprimir=False))
        self.agregar(self.tabla, estirar=1)

        self._barra = BarraAcciones(acciones, etiqueta=lambda f: f"Recibo {f['numero']} · {f['contraparte']}")
        self.contenido.addWidget(self._barra)

    @staticmethod
    def _texto_resumen(filas: list[dict]) -> str:
        """Pie de la tabla. Solo las ventas son «facturado»: un abono o una devolución
        no es una venta, y sumarlos juntos daba una cifra que no significaba nada."""
        t = ReciboController.totales(filas)
        partes = [f"{pesos(t['facturado'])} facturado"]
        if t["abonado"]:
            partes.append(f"{pesos(t['abonado'])} abonado")
        if t["devuelto"]:
            partes.append(f"{pesos(t['devuelto'])} devuelto")
        if t["sin_cobrar"]:
            partes.append(f"{pesos(t['sin_cobrar'])} sin cobrar")
        return "  ·  ".join(partes)

    def _devolver(self, fila: dict | None) -> None:
        if not fila:
            return
        if fila.get("tipo") != "venta" or not fila.get("venta_id"):
            Mensaje.information(
                self, "Devolver o anular",
                "Solo se puede devolver o anular una venta. Elige una fila de tipo «Venta».")
            return
        dialogo = DialogoDevolucion(fila["venta_id"], self.servicio, self)
        if dialogo.exec() and dialogo.resultado:
            # Lo devuelto vuelve al inventario: el catálogo que tienen en memoria
            # Vender e Inventario ya no es el de ahora.
            self.servicio.cache.invalidar("catalogo")
            self.window().avisar(f"Devolución N.º {dialogo.resultado['consecutivo']:04d} registrada.")
            self.refrescar()

    def _al_seleccionar(self, fila) -> None:
        self._barra.mostrar_para(fila)

    def _imprimir_lista(self) -> None:
        from interfaz.impresion import Reporte, ver_reporte
        recibos = list(self.tabla._todo)
        if not recibos:
            self.window().avisar("No hay recibos entre estas fechas para imprimir. Cambia el rango «Desde / hasta».", "aviso")
            return
        facturado = sum(r.get("total") or 0 for r in recibos)
        sin_cobrar = sum(r.get("pendiente") or 0 for r in recibos)
        desde = self._desde.date().toString("dd/MM/yyyy")
        hasta = self._hasta.date().toString("dd/MM/yyyy")
        filas = [[r.get("numero", ""), r.get("fecha", ""), r.get("tipo_etiqueta", ""),
                  r.get("contraparte", ""), pesos(r.get("total") or 0),
                  pesos(r["pendiente"]) if r.get("pendiente") else ""]
                 for r in recibos]
        rep = Reporte(
            "Recibos", ["Número", "Fecha", "Tipo", "Cliente", "Total", "Pendiente"],
            filas,
            etiqueta_tipo="RECIBOS",
            resumen=f"Del {desde} al {hasta}  ·  {len(recibos)} recibos.",
            columnas_numero={4, 5},
            caja_totales=[("Total facturado", pesos(facturado)),
                          ("Sin cobrar", pesos(sin_cobrar))])
        ver_reporte(self, rep, "Listado de recibos")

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
            al_fallar=lambda m: Mensaje.warning(self, "Facturas", m),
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
            al_fallar=lambda m: Mensaje.warning(self, "Recibo", m),
        )

    def _con_documento(self, datos: dict, fila: dict, imprimir: bool) -> None:
        if not datos.get("ok"):
            Mensaje.warning(self, "Recibo",
                                datos.get("error", "Este recibo no tiene detalle "
                                          "(su venta fue borrada)."))
            return
        motor = self._asegurar_motor()
        if imprimir:
            motor.imprimir(datos, ventana_padre=self)
            return

        # vista previa: se genera a un PDF temporal y se muestra en pantalla
        from utils import temporales
        temporal = temporales.ruta_pdf(f"DM_{fila['tipo_etiqueta']}_{fila['numero']}")
        motor.exportar_pdf(
            datos, temporal,
            al_terminar=lambda r: self._previa(r, datos),
            al_fallar=lambda m: Mensaje.warning(self, "PDF", m),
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
            self.window().avisar("No hay recibos entre estas fechas para guardar en PDF. Cambia el rango «Desde / hasta».", "aviso")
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
                Mensaje.information(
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
