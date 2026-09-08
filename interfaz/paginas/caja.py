"""Caja — la libreta del dinero.

Entradas y salidas que anotas a mano, aparte de las ventas y los fiados de la
tienda. Para no llevar el cuaderno: la app te guarda el saldo y te lo recuerda.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout

from controllers.caja_controller import CajaController
from interfaz import iconos, tema
from interfaz.dialogos.caja import DialogoApunte
from interfaz.paginas.base import PaginaBase
from interfaz.util import pesos
from interfaz.widgets.barra_acciones import BarraAcciones
from interfaz.widgets.tabla import Columna, TablaLista


class _Cifra(QFrame):
    def __init__(self, etiqueta: str):
        super().__init__()
        self.setObjectName("tarjeta")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 14, 18, 14)
        self._valor = QLabel("$0")
        self._valor.setObjectName("cifra")
        self._sub = QLabel(etiqueta)
        self._sub.setObjectName("subtitulo")
        lay.addWidget(self._valor)
        lay.addWidget(self._sub)

    def poner(self, valor: str, color: str | None = None) -> None:
        self._valor.setText(valor)
        if color:
            self._valor.setStyleSheet(f"color: {color};")


class PaginaCaja(PaginaBase):
    titulo = "Caja"
    proposito = ("Tu libreta del dinero: lo que entra y lo que sale, aparte de "
                 "las ventas. La app lleva el saldo para que no tengas que apuntarlo.")
    refresca_siempre = True

    def __init__(self, servicio):
        super().__init__(servicio)

        cifras = QHBoxLayout()
        cifras.setSpacing(14)
        self._c_saldo = _Cifra("Saldo (lo que tienes)")
        self._c_entra = _Cifra("Entró este mes")
        self._c_sale = _Cifra("Salió este mes")
        for c in (self._c_saldo, self._c_entra, self._c_sale):
            c.setFixedHeight(96)
            cifras.addWidget(c)
        self.contenido.addLayout(cifras)

        barra = QHBoxLayout()
        b_entra = QPushButton("  Entró plata")
        b_entra.setObjectName("primario")
        b_entra.setMinimumHeight(42)
        b_entra.setIcon(iconos.icono("mas", "#FFFFFF", 18))
        b_entra.clicked.connect(lambda: self._nuevo("entra"))
        barra.addWidget(b_entra)
        b_sale = QPushButton("  Salió plata")
        b_sale.setObjectName("peligro")
        b_sale.setMinimumHeight(42)
        b_sale.setIcon(iconos.icono("menos", tema.PELIGRO, 18))
        b_sale.clicked.connect(lambda: self._nuevo("sale"))
        barra.addWidget(b_sale)
        barra.addStretch(1)
        self._btn_lista = QPushButton("  Imprimir la libreta")
        self._btn_lista.setIcon(iconos.icono("facturas", tema.TEXTO, 16))
        self._btn_lista.clicked.connect(self._imprimir_lista)
        barra.addWidget(self._btn_lista)
        self.contenido.addLayout(barra)

        self.tabla = TablaLista(
            [
                Columna("Fecha", "fecha", ancho=180),
                Columna("¿De qué?", "concepto", estirar=True),
                Columna("Categoría", "categoria", ancho=170),
                Columna("Movimiento", "monto_con_signo", ancho=140, alinear_derecha=True,
                        formato=lambda v: ("+ " if v >= 0 else "− ") + pesos(abs(v)),
                        color=lambda f: tema.EXITO if f["monto_con_signo"] >= 0 else tema.PELIGRO,
                        orden=lambda f: f["fecha_iso"]),
            ],
            placeholder="Busca por concepto o categoría…",
            buscar_en=("categoria", "concepto"),
            vacio="Todavía no has anotado nada. Usa «Entró plata» / «Salió plata» arriba.",
            id_tabla="caja",
        )
        acciones = [("Editar", self._editar), ("Borrar", self._borrar)]
        self.tabla.con_acciones(acciones)
        self.tabla.seleccion.connect(lambda f: self._barra.mostrar_para(f))
        self.tabla.elegida.connect(self._editar)
        self.agregar(self.tabla, estirar=1)

        self._barra = BarraAcciones(
            acciones, etiqueta=lambda f: f"{f['concepto']}  —  "
            + (("+ " if f["monto_con_signo"] >= 0 else "− ") + pesos(abs(f["monto_con_signo"]))))
        self.contenido.addWidget(self._barra)

    # ------------------------------------------------------------------ datos

    def refrescar(self) -> None:
        self.servicio.ejecutar(CajaController().resumen, al_terminar=self._pintar_resumen,
                               al_fallar=lambda m: None)
        self.servicio.ejecutar(CajaController().listar, al_terminar=self.tabla.cargar,
                               al_fallar=lambda m: QMessageBox.warning(self, "Caja", m))

    def _pintar_resumen(self, r: dict) -> None:
        self._resumen = r
        saldo = r["saldo"]
        self._c_saldo.poner(pesos(saldo),
                            tema.EXITO if saldo >= 0 else tema.PELIGRO)
        self._c_entra.poner("+ " + pesos(r["entra_mes"]), tema.EXITO)
        self._c_sale.poner("− " + pesos(r["sale_mes"]), tema.PELIGRO)

    def _imprimir_lista(self) -> None:
        from interfaz.impresion import previsualizar_caja
        previsualizar_caja(self, list(self.tabla._todo), getattr(self, "_resumen", {}))

    # ------------------------------------------------------------------ acciones

    def _nuevo(self, tipo: str) -> None:
        if DialogoApunte(tipo, None, self).exec():
            self.window().avisar("Anotado en la caja." + (" +" if tipo == "entra" else " −"))
            self.refrescar()

    def _editar(self, fila: dict | None) -> None:
        if fila and DialogoApunte(fila["tipo"], fila, self).exec():
            self.window().avisar("Apunte corregido.")
            self.refrescar()

    def _borrar(self, fila: dict | None) -> None:
        if not fila:
            return
        if QMessageBox.question(
            self, "Borrar apunte",
            f"¿Borrar «{fila['concepto']}»? No se puede deshacer.",
        ) != QMessageBox.StandardButton.Yes:
            return
        self.servicio.ejecutar(
            CajaController().eliminar, fila["id"],
            al_terminar=lambda res: (self.window().avisar("Apunte borrado.", "info"), self.refrescar()),
            al_fallar=lambda m: QMessageBox.warning(self, "Caja", m),
        )
