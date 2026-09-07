"""Inventario — el catálogo de productos.

Tabla con búsqueda (sin paginar), alta/edición, y las tres formas de mover el
stock: ingreso de mercancía, ajuste y —solo para ver— el libro de movimientos.
El stock nunca se edita a mano: eso es la regla ① del plan y la ponen los
controllers.
"""

from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QMessageBox, QPushButton

from controllers.inventario_controller import InventarioController
from controllers.producto_controller import ProductoController
from interfaz import tema
from interfaz.dialogos.inventario import DialogoMovimientos, DialogoProducto, DialogoStock
from interfaz.paginas.base import PaginaBase
from interfaz.util import cant_unidad, pesos
from interfaz.widgets.barra_acciones import BarraAcciones
from interfaz.widgets.tabla import Columna, TablaLista


class PaginaInventario(PaginaBase):
    titulo = "Inventario"
    proposito = ("Tu catálogo de productos con su precio y sus existencias. El "
                 "stock no se edita a mano: entra con un ingreso y se corrige con un ajuste.")

    def __init__(self, servicio):
        super().__init__(servicio)

        # ---- barra de arriba ----
        barra = QHBoxLayout()
        self._btn_nuevo = QPushButton("Nuevo producto")
        self._btn_nuevo.setObjectName("primario")
        self._btn_nuevo.clicked.connect(self._nuevo)
        barra.addWidget(self._btn_nuevo)
        barra.addStretch(1)
        self.contenido.addLayout(barra)

        # ---- tabla ----
        self.tabla = TablaLista(
            [
                Columna("Código", "codigo", ancho=95),
                Columna("Producto", "nombre", estirar=True),
                Columna("Categoría", "categoria", ancho=170),
                Columna("Precio", "precio", formato=pesos, alinear_derecha=True, ancho=110),
                Columna("Stock", "stock",
                        formato=lambda v: f"{v:g}", alinear_derecha=True, ancho=90,
                        color=lambda f: tema.ADVERTENCIA if f.get("bajo_stock") else None),
                Columna("Mínimo", "stock_minimo",
                        formato=lambda v: f"{v:g}", alinear_derecha=True, ancho=85),
            ],
            placeholder="Busca por nombre o código, o escanea el código de barras…",
            vacio="Todavía no tienes productos. Toca «Nuevo producto» para empezar.",
        )
        acciones = [
            ("Ingresó mercancía", self._ingreso),
            ("Ajustar stock", self._ajuste),
            ("Editar", self._editar),
            ("Ver movimientos", self._movimientos),
            ("Borrar", self._borrar),
        ]
        self.tabla.con_acciones(acciones)
        self.tabla.seleccion.connect(self._al_seleccionar)
        self.tabla.elegida.connect(self._editar)
        self.tabla.busqueda.returnPressed.connect(self._buscar_barras)
        self.agregar(self.tabla, estirar=1)

        self._barra = BarraAcciones(
            acciones, etiqueta=lambda f: f"{f['nombre']}  —  {cant_unidad(f['stock'], f['unidad_texto'])}")
        self.contenido.addWidget(self._barra)

    # ------------------------------------------------------------------ datos

    def refrescar(self) -> None:
        self.servicio.ejecutar(
            ProductoController().listar_dict,
            al_terminar=self.tabla.cargar,
            al_fallar=lambda m: QMessageBox.warning(self, "Inventario", m),
        )

    def al_entrar(self) -> None:
        super().al_entrar()
        self.tabla.enfocar_busqueda()

    def _al_seleccionar(self, fila) -> None:
        self._barra.mostrar_para(fila)

    def _buscar_barras(self) -> None:
        """Si lo tecleado/escaneado es exactamente un código de barras, abre ese
        producto (un lector USB escribe el código y da Enter)."""
        codigo = self.tabla.busqueda.text().strip()
        if len(codigo) < 6:
            return
        self.servicio.ejecutar(
            ProductoController().buscar_dict_por_codigo_barras, codigo,
            al_terminar=self._abrir_por_barras,
        )

    def _abrir_por_barras(self, prod: dict | None) -> None:
        if prod is None:
            return
        self.tabla.busqueda.clear()
        if DialogoProducto(self.servicio, prod, self).exec():
            self.refrescar()

    # ------------------------------------------------------------------ acciones

    def _nuevo(self) -> None:
        dlg = DialogoProducto(self.servicio, None, self)
        if dlg.exec():
            self.refrescar()

    def _editar(self, fila: dict | None) -> None:
        if not fila:
            return
        dlg = DialogoProducto(self.servicio, fila, self)
        if dlg.exec():
            self.refrescar()

    def _ingreso(self, fila: dict | None) -> None:
        if fila and DialogoStock(fila, "produccion", self).exec():
            self.refrescar()

    def _ajuste(self, fila: dict | None) -> None:
        if fila and DialogoStock(fila, "ajuste", self).exec():
            self.refrescar()

    def _movimientos(self, fila: dict | None) -> None:
        if not fila:
            return
        self.servicio.ejecutar(
            InventarioController().listar_movimientos, fila["id"],
            al_terminar=lambda movs: DialogoMovimientos(fila, movs, self).exec(),
            al_fallar=lambda m: QMessageBox.warning(self, "Movimientos", m),
        )

    def _borrar(self, fila: dict | None) -> None:
        if not fila:
            return
        if QMessageBox.question(
            self, "Borrar producto",
            f"¿Borrar «{fila['nombre']}»? No se puede deshacer.",
        ) != QMessageBox.StandardButton.Yes:
            return
        self.servicio.ejecutar(
            ProductoController().eliminar, fila["id"],
            al_terminar=self._resultado_borrar,
            al_fallar=lambda m: QMessageBox.warning(self, "Borrar", m),
        )

    def _resultado_borrar(self, res: dict) -> None:
        if res.get("ok"):
            self.refrescar()
            return
        detalle = ""
        if res.get("detalles"):
            detalle = "\n\n" + "\n".join(f"• {d}" for d in res["detalles"])
        QMessageBox.warning(
            self, res.get("titulo", "No se puede borrar"),
            res.get("error", "No se pudo borrar.") + detalle,
        )
