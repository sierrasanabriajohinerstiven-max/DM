"""Inventario — el catálogo de productos.

Tabla con búsqueda (sin paginar), alta/edición, y las tres formas de mover el
stock: ingreso de mercancía, ajuste y —solo para ver— el libro de movimientos.
El stock nunca se edita a mano: eso es la regla ① del plan y la ponen los
controllers.
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from controllers.inventario_controller import InventarioController
from controllers.producto_controller import ProductoController
from interfaz import tema
from interfaz.dialogos.inventario import DialogoMovimientos, DialogoProducto, DialogoStock
from interfaz.paginas.base import PaginaBase
from interfaz.util import pesos
from interfaz.widgets.tabla import Columna, TablaLista


class PaginaInventario(PaginaBase):
    titulo = "Inventario"
    proposito = ("Tu catálogo de productos con su precio y sus existencias. El "
                 "stock no se edita a mano: entra con un ingreso y se corrige con un ajuste.")

    def __init__(self, servicio):
        super().__init__(servicio)

        # ---- barra de arriba ----
        barra = QHBoxLayout()
        self._btn_nuevo = QPushButton("＋  Nuevo producto")
        self._btn_nuevo.setObjectName("primario")
        self._btn_nuevo.clicked.connect(self._nuevo)
        barra.addWidget(self._btn_nuevo)
        barra.addStretch(1)
        self.contenido.addLayout(barra)

        # ---- tabla ----
        self.tabla = TablaLista(
            [
                Columna("Código", "codigo", ancho=90),
                Columna("Producto", "nombre", estirar=True),
                Columna("Categoría", "categoria"),
                Columna("Precio", "precio", formato=pesos, alinear_derecha=True),
                Columna("Stock", "stock",
                        formato=lambda v: f"{v:g}", alinear_derecha=True,
                        color=lambda f: tema.ADVERTENCIA if f.get("bajo_stock") else None),
                Columna("Mínimo", "stock_minimo",
                        formato=lambda v: f"{v:g}", alinear_derecha=True),
            ],
            placeholder="Busca un producto por nombre o código…",
        )
        self.tabla.seleccion.connect(self._al_seleccionar)
        self.tabla.elegida.connect(lambda f: self._editar(f))
        self.agregar(self.tabla, estirar=1)

        # ---- acciones sobre la fila elegida ----
        self._acciones = QFrame()
        fila = QHBoxLayout(self._acciones)
        fila.setContentsMargins(0, 0, 0, 0)
        self._btn_ingreso = self._accion(fila, "Ingresó mercancía", self._ingreso)
        self._btn_ajuste = self._accion(fila, "Ajustar stock", self._ajuste)
        self._btn_editar = self._accion(fila, "Editar", self._editar)
        self._btn_movs = self._accion(fila, "Ver movimientos", self._movimientos)
        fila.addStretch(1)
        self._btn_borrar = self._accion(fila, "Borrar", self._borrar)
        self._btn_borrar.setObjectName("peligro")
        self.contenido.addWidget(self._acciones)
        self._acciones.setEnabled(False)

    def _accion(self, layout, texto, slot) -> QPushButton:
        b = QPushButton(texto)
        b.clicked.connect(lambda: slot(self.tabla.fila_activa()))
        layout.addWidget(b)
        return b

    # ------------------------------------------------------------------ datos

    def refrescar(self) -> None:
        self.servicio.ejecutar(
            ProductoController().listar_dict,
            al_terminar=self.tabla.cargar,
            al_fallar=lambda m: QMessageBox.warning(self, "Inventario", m),
        )

    def _al_seleccionar(self, fila) -> None:
        self._acciones.setEnabled(fila is not None)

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
