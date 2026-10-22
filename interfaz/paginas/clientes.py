"""Clientes — la libreta.

Solo hace falta registrar a alguien cuando va a quedar debiendo o hay que
llevarle el pedido; el resto de ventas caen en "Cliente de mostrador".
"""

from __future__ import annotations

from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QPushButton

from controllers.cliente_controller import ClienteController
from controllers.venta_controller import VentaController
from interfaz import iconos, tema
from interfaz.dialogos.cliente import DialogoCliente, DialogoHistorialCliente
from interfaz.paginas.base import PaginaBase
from interfaz.widgets.barra_acciones import BarraAcciones
from interfaz.widgets.tabla import Columna, TablaLista
from interfaz.dialogos.mensaje import Mensaje


def _cargar_clientes() -> list[dict]:
    """Corre en un hilo. Cada cliente + si está bloqueado por mora (se calcula,
    no se guarda: utils/bloqueo_clientes)."""
    from controllers.configuracion_controller import dias_plazo_fiado
    from database.db import SessionLocal
    from utils.bloqueo_clientes import clientes_bloqueados

    with SessionLocal() as session:
        bloqueados = clientes_bloqueados(session, dias_plazo_fiado(session))

    filas = []
    for c in ClienteController().listar():
        filas.append({
            "id": c.id,
            "nombre": c.nombre,
            "identificacion": c.identificacion or "",
            "tipo_documento": c.tipo_documento.value if c.tipo_documento else "",
            "telefono": c.telefono,
            "telefono_alterno": c.telefono_alterno,
            "correo": c.correo,
            "representante": c.representante,
            "es_tienda": c.es_tienda,
            "es_reparto": c.es_reparto,
            "direccion": c.direccion,
            "barrio": c.barrio,
            "municipio": c.municipio,
            "zona": c.zona or "",
            "notas": c.notas,
            "bloqueado": c.id in bloqueados,
            "clase": "Tienda" if c.es_tienda else "Mostrador",
        })
    return filas


class PaginaClientes(PaginaBase):
    icono = "clientes"
    titulo = "Clientes"
    proposito = ("Tu libreta de clientes. Solo hace falta registrar a alguien "
                 "cuando va a quedar debiendo o hay que llevarle el pedido.")
    refresca_siempre = True   # siempre muestra datos al día

    def __init__(self, servicio):
        super().__init__(servicio)
        self._todos: list[dict] = []
        self._filtro = "todos"

        # ---- barra ----
        barra = QHBoxLayout()
        self._btn_nuevo = QPushButton("  Nuevo cliente")
        self._btn_nuevo.setObjectName("primario")
        self._btn_nuevo.setIcon(iconos.icono("mas", "#FFFFFF", 18))
        self._btn_nuevo.setToolTip("Registrar un cliente  (Ctrl+N)")
        self._btn_nuevo.clicked.connect(self._nuevo)
        barra.addWidget(self._btn_nuevo)
        barra.addSpacing(20)

        self._grupo_filtro = QButtonGroup(self)
        for clave, texto in [("todos", "Todos"), ("mostrador", "De mostrador"), ("tienda", "Tiendas (mayoristas)")]:
            b = QPushButton(texto)
            b.setCheckable(True)
            b.setChecked(clave == "todos")
            b.clicked.connect(lambda _=False, k=clave: self._cambiar_filtro(k))
            self._grupo_filtro.addButton(b)
            barra.addWidget(b)
        barra.addStretch(1)
        self._btn_imprimir = QPushButton("  Imprimir la lista")
        self._btn_imprimir.setIcon(iconos.icono("imprimir", tema.TEXTO, 18))
        self._btn_imprimir.setToolTip("Ver la lista de clientes en hoja carta y de ahí "
                                      "imprimirla o guardarla en PDF")
        self._btn_imprimir.clicked.connect(self._imprimir_lista)
        barra.addWidget(self._btn_imprimir)
        self.contenido.addLayout(barra)

        # ---- tabla ----
        self.tabla = TablaLista(
            [
                Columna("Nombre", "nombre", estirar=True),
                Columna("Teléfono", "telefono", ancho=140),
                Columna("Zona", "zona", ancho=150),
                Columna("Tipo", "clase", ancho=110),
                Columna("Estado", "bloqueado", ancho=170,
                        formato=lambda v: "Bloqueado por mora" if v else "",
                        color=lambda f: tema.PELIGRO if f.get("bloqueado") else None),
            ],
            placeholder="Busca por nombre o teléfono…",
            buscar_en=("telefono", "nombre"),
            vacio="Todavía no tienes clientes registrados.",
            id_tabla="clientes",
            icono_vacio="clientes",
        )
        acciones = [
            ("Editar", self._editar),
            ("Ver compras", self._historial),
            ("Borrar", self._borrar),
        ]
        self.tabla.con_acciones(acciones)
        self.tabla.seleccion.connect(lambda f: self._barra.mostrar_para(f))
        self.tabla.elegida.connect(self._editar)
        self.agregar(self.tabla, estirar=1)

        self._barra = BarraAcciones(
            acciones, etiqueta=lambda f: f"{f['nombre']}  ·  {f['telefono']}")
        self.contenido.addWidget(self._barra)

    def al_entrar(self) -> None:
        super().al_entrar()
        self.tabla.enfocar_busqueda()

    # ------------------------------------------------------------------ datos

    def refrescar(self) -> None:
        self.servicio.ejecutar(
            _cargar_clientes,
            al_terminar=self._datos,
            al_fallar=lambda m: Mensaje.warning(self, "Clientes", m),
        )

    def _datos(self, filas: list[dict]) -> None:
        self._todos = filas
        self._aplicar_filtro()

    def _cambiar_filtro(self, clave: str) -> None:
        self._filtro = clave
        self._aplicar_filtro()

    def _imprimir_lista(self) -> None:
        from interfaz.impresion import Reporte, ver_reporte
        clientes = list(self.tabla._todo)
        if not clientes:
            self.window().avisar("No hay clientes en esta lista para imprimir. Cambia el filtro o agrega clientes.", "aviso")
            return
        titulo = {"tienda": "Clientes — tiendas (mayoristas)",
                  "mostrador": "Clientes de mostrador"}.get(self._filtro, "Clientes")
        filas = [[c["nombre"], c.get("telefono") or "", c.get("zona") or "",
                  c["clase"], "Bloqueado por mora" if c.get("bloqueado") else ""]
                 for c in clientes]
        rep = Reporte(
            titulo, ["Nombre", "Teléfono", "Zona", "Tipo", "Estado"], filas,
            etiqueta_tipo="CLIENTES",
            resumen=f"{len(filas)} cliente(s).")
        ver_reporte(self, rep, "Lista de clientes")

    def _aplicar_filtro(self) -> None:
        if self._filtro == "tienda":
            filas = [c for c in self._todos if c["es_tienda"]]
        elif self._filtro == "mostrador":
            filas = [c for c in self._todos if not c["es_tienda"]]
        else:
            filas = self._todos
        self.tabla.cargar(filas)

    # ------------------------------------------------------------------ acciones

    def accion_nueva(self) -> None:
        self._nuevo()

    def _nuevo(self) -> None:
        if DialogoCliente(None, self).exec():
            self.window().avisar("Cliente registrado.")
            self.servicio.cache.invalidar("clientes_vender")
            self.refrescar()

    def _editar(self, fila: dict | None) -> None:
        if fila and DialogoCliente(fila, self).exec():
            self.window().avisar("Cambios del cliente guardados.")
            self.servicio.cache.invalidar("clientes_vender")
            self.refrescar()

    def _historial(self, fila: dict | None) -> None:
        if not fila:
            return
        self.servicio.ejecutar(
            VentaController().historial_cliente, fila["id"],
            al_terminar=lambda compras: DialogoHistorialCliente(fila, compras, self).exec(),
            al_fallar=lambda m: Mensaje.warning(self, "Compras", m),
        )

    def _borrar(self, fila: dict | None) -> None:
        if not fila:
            return
        if Mensaje.question(
            self, "Borrar cliente",
            f"¿Borrar a «{fila['nombre']}»? No se puede deshacer.",
        ) != Mensaje.StandardButton.Yes:
            return
        self.servicio.ejecutar(
            ClienteController().eliminar, fila["id"],
            al_terminar=self._resultado_borrar,
            al_fallar=lambda m: Mensaje.warning(self, "Borrar", m),
        )

    def _resultado_borrar(self, res: dict) -> None:
        if res.get("ok"):
            self.window().avisar("Cliente borrado.", "info")
            self.servicio.cache.invalidar("clientes_vender")
            self.refrescar()
            return
        detalle = ""
        if res.get("detalles"):
            detalle = "\n\n" + "\n".join(f"• {d}" for d in res["detalles"])
        Mensaje.warning(
            self, res.get("titulo", "No se puede borrar"),
            res.get("error", "No se pudo borrar.") + detalle,
        )
