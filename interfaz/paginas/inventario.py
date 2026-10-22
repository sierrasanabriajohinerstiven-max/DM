"""Inventario — el catálogo de productos.

Tabla con búsqueda (sin paginar), alta/edición, y las tres formas de mover el
stock: ingreso de mercancía, ajuste y —solo para ver— el libro de movimientos.
El stock nunca se edita a mano: eso es la regla ① del plan y la ponen los
controllers.
"""

from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QPushButton

from controllers.inventario_controller import InventarioController
from controllers.producto_controller import ProductoController
from interfaz import iconos, tema
from interfaz.dialogos.inventario import DialogoMovimientos, DialogoProducto, DialogoStock
from interfaz.paginas.base import PaginaBase
from interfaz.util import cant_unidad, pesos
from interfaz.widgets.barra_acciones import BarraAcciones
from interfaz.widgets.tabla import Columna, TablaLista
from interfaz.dialogos.mensaje import Mensaje


class PaginaInventario(PaginaBase):
    icono = "inventario"
    titulo = "Inventario"
    proposito = ("Tu catálogo de productos con su precio y sus existencias. El "
                 "stock no se edita a mano: entra con un ingreso y se corrige con un ajuste.")
    refresca_siempre = True   # siempre muestra datos al día

    def __init__(self, servicio):
        super().__init__(servicio)

        # ---- barra de arriba ----
        barra = QHBoxLayout()
        self._btn_nuevo = QPushButton("  Nuevo producto")
        self._btn_nuevo.setObjectName("primario")
        self._btn_nuevo.setIcon(iconos.icono("mas", "#FFFFFF", 18))
        self._btn_nuevo.setToolTip("Agregar un producto  (Ctrl+N)")
        self._btn_nuevo.clicked.connect(self._nuevo)
        barra.addWidget(self._btn_nuevo)
        barra.addStretch(1)
        self._btn_imprimir = QPushButton("  Imprimir lo que se está por acabar")
        self._btn_imprimir.setIcon(iconos.icono("imprimir", tema.TEXTO, 18))
        self._btn_imprimir.setToolTip("Ver en hoja carta la lista de productos bajo el "
                                      "mínimo y de ahí imprimirla o guardarla en PDF")
        self._btn_imprimir.clicked.connect(self._imprimir_bajo_stock)
        barra.addWidget(self._btn_imprimir)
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
            placeholder="Busca un producto por nombre o código…",
            vacio="Todavía no tienes productos. Toca «Nuevo producto» para empezar.",
            id_tabla="inventario",
            icono_vacio="inventario",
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
        self.agregar(self.tabla, estirar=1)

        self._barra = BarraAcciones(
            acciones, etiqueta=lambda f: f"{f['nombre']}  —  {cant_unidad(f['stock'], f['unidad_texto'])}")
        self.contenido.addWidget(self._barra)

    # ------------------------------------------------------------------ datos

    def refrescar(self) -> None:
        # el catálogo casi no cambia; se cachea y solo se relee tras un cambio
        self.servicio.ejecutar_cacheado(
            "catalogo", ProductoController().listar_dict,
            al_terminar=self.tabla.cargar,
            al_fallar=lambda m: Mensaje.warning(self, "Inventario", m),
        )

    def _recargar_catalogo(self) -> None:
        self.servicio.cache.invalidar("catalogo")
        self.refrescar()

    def _imprimir_bajo_stock(self) -> None:
        from interfaz.impresion import Reporte, ver_reporte
        bajos = [p for p in self.tabla._todo if p.get("bajo_stock")]
        if not bajos:
            self.window().avisar("Ningún producto está por debajo del mínimo: por ahora no hace falta pedir nada al proveedor.", "info")
            return
        bajos.sort(key=lambda p: p["nombre"])
        filas = [[p.get("codigo", ""), p["nombre"],
                  f"{p['stock']:g}", f"{p['stock_minimo']:g}"] for p in bajos]
        rep = Reporte(
            "Productos por acabarse",
            ["Código", "Producto", "Quedan", "Mínimo"], filas,
            etiqueta_tipo="BAJO STOCK",
            resumen=f"{len(bajos)} producto(s) por debajo del mínimo. "
                    "Sirve para armar el pedido al proveedor.",
            columnas_numero={2, 3})
        ver_reporte(self, rep, "Productos por acabarse")

    def al_entrar(self) -> None:
        super().al_entrar()
        self.tabla.enfocar_busqueda()

    def _al_seleccionar(self, fila) -> None:
        self._barra.mostrar_para(fila)

    # ------------------------------------------------------------------ acciones

    def accion_nueva(self) -> None:
        self._nuevo()

    def _nuevo(self) -> None:
        if DialogoProducto(self.servicio, None, self).exec():
            self.window().avisar("Producto agregado al inventario.")
            self._recargar_catalogo()

    def _editar(self, fila: dict | None) -> None:
        if fila and DialogoProducto(self.servicio, fila, self).exec():
            self.window().avisar("Cambios del producto guardados.")
            self._recargar_catalogo()

    def _ingreso(self, fila: dict | None) -> None:
        if fila and DialogoStock(fila, "produccion", self).exec():
            self.window().avisar(f"Entró mercancía de «{fila['nombre']}».")
            self._recargar_catalogo()

    def _ajuste(self, fila: dict | None) -> None:
        if fila and DialogoStock(fila, "ajuste", self).exec():
            self.window().avisar(f"Stock de «{fila['nombre']}» ajustado.")
            self._recargar_catalogo()

    def _movimientos(self, fila: dict | None) -> None:
        if not fila:
            return
        self.servicio.ejecutar(
            InventarioController().listar_movimientos, fila["id"],
            al_terminar=lambda movs: DialogoMovimientos(fila, movs, self).exec(),
            al_fallar=lambda m: Mensaje.warning(self, "Movimientos", m),
        )

    def _borrar(self, fila: dict | None) -> None:
        if not fila:
            return
        if Mensaje.question(
            self, "Borrar producto",
            f"¿Borrar «{fila['nombre']}»? No se puede deshacer.",
        ) != Mensaje.StandardButton.Yes:
            return
        self.servicio.ejecutar(
            ProductoController().eliminar, fila["id"],
            al_terminar=self._resultado_borrar,
            al_fallar=lambda m: Mensaje.warning(self, "Borrar", m),
        )

    def _resultado_borrar(self, res: dict) -> None:
        if res.get("ok"):
            self.window().avisar("Producto borrado.", "info")
            self._recargar_catalogo()
            return
        detalle = ""
        if res.get("detalles"):
            detalle = "\n\n" + "\n".join(f"• {d}" for d in res["detalles"])
        Mensaje.warning(
            self, res.get("titulo", "No se puede borrar"),
            res.get("error", "No se pudo borrar.") + detalle,
        )
