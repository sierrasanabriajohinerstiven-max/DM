"""Historial — la bitácora de todo lo que ha pasado.

Cada venta, abono, ingreso de mercancía y ajuste, con su fecha y a quién
involucró. Solo para consultar; no se puede editar.
"""

from __future__ import annotations

from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QPushButton

from controllers.historial_controller import HistorialController
from interfaz.paginas.base import PaginaBase
from interfaz.widgets.tabla import Columna, TablaLista
from interfaz.dialogos.mensaje import Mensaje

TIPOS = [
    ("todos", "Todo"),
    ("venta", "Ventas"),
    ("abono_cliente", "Abonos"),
    ("devolucion", "Devoluciones"),
    ("produccion", "Ingresos de mercancía"),
    ("ajuste_inventario", "Ajustes"),
]


class PaginaHistorial(PaginaBase):
    icono = "historial"
    titulo = "Historial"
    proposito = ("Todo lo que ha pasado en la tienda, de lo más reciente a lo más "
                 "viejo. Solo para consultar.")
    refresca_siempre = True

    def __init__(self, servicio):
        super().__init__(servicio)
        self._todo: list[dict] = []
        self._tipo = "todos"

        barra = QHBoxLayout()
        g = QButtonGroup(self)
        for clave, texto in TIPOS:
            b = QPushButton(texto)
            b.setCheckable(True)
            b.setChecked(clave == "todos")
            b.clicked.connect(lambda _=False, k=clave: self._set_tipo(k))
            g.addButton(b)
            barra.addWidget(b)
        barra.addStretch(1)
        self.contenido.addLayout(barra)

        self.tabla = TablaLista(
            [
                Columna("Fecha", "fecha", ancho=160),
                Columna("Qué pasó", "descripcion", estirar=True),
                Columna("Quién", "involucrados", ancho=190),
            ],
            placeholder="Busca en el historial…",
            buscar_en=("involucrados", "descripcion"),
            vacio="Todavía no ha pasado nada que registrar.",
            id_tabla="historial",
            icono_vacio="historial",
        )
        self.agregar(self.tabla, estirar=1)

    def al_entrar(self) -> None:
        super().al_entrar()
        self.tabla.enfocar_busqueda()

    def _set_tipo(self, clave: str) -> None:
        self._tipo = clave
        self._aplicar()

    def refrescar(self) -> None:
        self.servicio.ejecutar(
            HistorialController().listar,
            al_terminar=self._datos,
            al_fallar=lambda m: Mensaje.warning(self, "Historial", m),
        )

    def _datos(self, filas: list[dict]) -> None:
        self._todo = filas
        self._aplicar()

    def _aplicar(self) -> None:
        filas = (self._todo if self._tipo == "todos"
                 else [h for h in self._todo if h["tipo"] == self._tipo])
        self.tabla.cargar(filas)
