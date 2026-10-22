"""Pedidos — la libreta de encargos.

Para no llevar el cuaderno: lo que hay que comprarle a un proveedor para surtir,
y lo que pidió una tienda mayorista. La app lo guarda y avisa si tiene fecha.
No toca el inventario ni las ventas.
"""

from __future__ import annotations

from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QPushButton

from controllers.pedido_controller import PedidoController
from interfaz import iconos, tema
from interfaz.dialogos.pedido import DialogoPedido
from interfaz.paginas.base import PaginaBase
from interfaz.widgets.barra_acciones import BarraAcciones
from interfaz.widgets.tabla import Columna, TablaLista
from interfaz.dialogos.mensaje import Mensaje


class PaginaPedidos(PaginaBase):
    icono = "pedidos"
    titulo = "Pedidos"
    proposito = ("Tu libreta de encargos: lo que hay que comprar para surtir y lo "
                 "que pidieron las tiendas. Se anota, se marca «listo» y ya.")
    refresca_siempre = True

    def __init__(self, servicio):
        super().__init__(servicio)
        self._filtro = "pendientes"

        barra = QHBoxLayout()
        self._btn_nuevo = QPushButton("  Nuevo pedido")
        self._btn_nuevo.setObjectName("primario")
        self._btn_nuevo.setIcon(iconos.icono("mas", "#FFFFFF", 18))
        self._btn_nuevo.clicked.connect(self._nuevo)
        barra.addWidget(self._btn_nuevo)
        barra.addSpacing(20)

        self._grupo = QButtonGroup(self)
        for clave, texto in [("pendientes", "Pendientes"), ("negocio", "Para surtir"),
                             ("tienda", "De tiendas"), ("todos", "Todos")]:
            b = QPushButton(texto)
            b.setCheckable(True)
            b.setChecked(clave == "pendientes")
            b.clicked.connect(lambda _=False, c=clave: self._cambiar_filtro(c))
            self._grupo.addButton(b)
            barra.addWidget(b)
        barra.addStretch(1)
        self._btn_imprimir = QPushButton("  Imprimir la lista")
        self._btn_imprimir.setIcon(iconos.icono("imprimir", tema.TEXTO, 18))
        self._btn_imprimir.setToolTip("Ver los pedidos en hoja carta y de ahí "
                                      "imprimirlos o guardarlos en PDF")
        self._btn_imprimir.clicked.connect(self._imprimir_lista)
        barra.addWidget(self._btn_imprimir)
        self.contenido.addLayout(barra)

        self.tabla = TablaLista(
            [
                Columna("Para quién", "para_quien", estirar=True),
                Columna("Tipo", "tipo_etiqueta", ancho=130),
                Columna("Qué lleva", "detalle", ancho=300,
                        formato=lambda v: " · ".join(str(v).split("\n"))[:90]),
                Columna("Para cuándo", "cuando_texto", ancho=130,
                        orden=lambda f: f.get("dias_para") if f.get("dias_para") is not None else 9999,
                        color=lambda f: tema.PELIGRO if (f.get("dias_para") is not None
                                                         and f["dias_para"] <= 1
                                                         and not f["listo"]) else None),
                Columna("Estado", "listo", ancho=120,
                        formato=lambda v: "Listo" if v else "Pendiente",
                        color=lambda f: tema.TEXTO_TENUE if f["listo"] else tema.ADVERTENCIA),
            ],
            placeholder="Busca por proveedor, tienda o contenido…",
            buscar_en=("para_quien", "detalle"),
            vacio="No tienes pedidos anotados. Usa «Nuevo pedido».",
            id_tabla="pedidos",
            icono_vacio="pedidos",
        )

        acciones = [
            ("Marcar como listo / pendiente", self._alternar),
            ("Editar", self._editar),
            ("Borrar", self._borrar),
        ]
        self.tabla.con_acciones(acciones)
        self.tabla.seleccion.connect(lambda f: self._barra.mostrar_para(f))
        self.tabla.elegida.connect(self._editar)
        self.agregar(self.tabla, estirar=1)

        self._barra = BarraAcciones(
            acciones, etiqueta=lambda f: f"{f['para_quien']}  —  {f['tipo_etiqueta']}")
        self.contenido.addWidget(self._barra)
        self._motor = None

    # ------------------------------------------------------------------ datos

    def _cambiar_filtro(self, clave: str) -> None:
        self._filtro = clave
        self.refrescar()

    def _imprimir_lista(self) -> None:
        from interfaz.impresion import Reporte, ver_reporte
        pedidos = list(self.tabla._todo)
        if not pedidos:
            self.window().avisar("No hay pedidos en esta lista para imprimir. Cambia el filtro o anota un pedido.", "aviso")
            return
        titulo = {"pendientes": "Pedidos pendientes", "negocio": "Pedidos para surtir",
                  "tienda": "Pedidos de tiendas"}.get(self._filtro, "Pedidos")
        filas = [[p["para_quien"], p["tipo_etiqueta"],
                  " · ".join(str(p["detalle"]).split("\n")),
                  p.get("cuando_texto") or "",
                  "Listo" if p["listo"] else "Pendiente"]
                 for p in pedidos]
        rep = Reporte(
            titulo, ["Para quién", "Tipo", "Qué lleva", "Para cuándo", "Estado"],
            filas, etiqueta_tipo="PEDIDOS", resumen=f"{len(pedidos)} pedido(s).")
        ver_reporte(self, rep, "Lista de pedidos")

    def refrescar(self) -> None:
        estado = "pendiente" if self._filtro == "pendientes" else None
        tipo = self._filtro if self._filtro in ("negocio", "tienda") else None
        self.servicio.ejecutar(
            lambda: PedidoController().listar(estado, tipo),
            al_terminar=self.tabla.cargar,
            al_fallar=lambda m: Mensaje.warning(self, "Pedidos", m),
        )

    # ------------------------------------------------------------------ acciones

    def _nuevo(self) -> None:
        if DialogoPedido(None, self).exec():
            self.window().avisar("Pedido anotado.")
            self.refrescar()

    def _editar(self, fila: dict | None) -> None:
        if fila and DialogoPedido(fila, self).exec():
            self.window().avisar("Pedido actualizado.")
            self.refrescar()

    def _alternar(self, fila: dict | None) -> None:
        if not fila:
            return
        self.servicio.ejecutar(
            PedidoController().marcar, fila["id"], not fila["listo"],
            al_terminar=lambda _res: (
                self.window().avisar("Pedido marcado como listo." if not fila["listo"]
                                     else "Pedido de vuelta a pendientes."),
                self.refrescar()),
            al_fallar=lambda m: Mensaje.warning(self, "Pedidos", m),
        )

    def _borrar(self, fila: dict | None) -> None:
        if not fila:
            return
        if Mensaje.question(
            self, "Borrar pedido",
            f"¿Borrar el pedido de «{fila['para_quien']}»?",
        ) != Mensaje.StandardButton.Yes:
            return
        self.servicio.ejecutar(
            PedidoController().eliminar, fila["id"],
            al_terminar=lambda _res: (self.window().avisar("Pedido borrado.", "info"), self.refrescar()),
            al_fallar=lambda m: Mensaje.warning(self, "Pedidos", m),
        )

