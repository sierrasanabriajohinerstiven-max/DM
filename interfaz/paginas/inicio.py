"""Inicio — la foto del negocio de un vistazo.

Lo primero: un botón grande para vender. Después, tres cifras (lo vendido hoy,
lo que te deben, lo que se está por acabar) que llevan a su apartado. Y una
lista corta de lo que necesita tu atención.  (Plan §8.3.)
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from controllers.dashboard_controller import DashboardController
from interfaz import tema
from interfaz.paginas.base import PaginaBase
from interfaz.util import pesos
from interfaz.widgets.tabla import Columna, TablaLista


class _Tarjeta(QFrame):
    """Una cifra grande con su etiqueta. Toda la tarjeta es un enlace."""

    clic = Signal()

    def __init__(self, etiqueta: str, ir_a: str = ""):
        super().__init__()
        self.ir_a = ir_a
        if ir_a:
            self.setObjectName("tarjetaLink")
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        else:
            self.setObjectName("tarjeta")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        self._valor = QLabel("—")
        self._valor.setObjectName("cifra")
        self._sub = QLabel(etiqueta)
        self._sub.setObjectName("subtitulo")
        lay.addWidget(self._valor)
        lay.addWidget(self._sub)

    def poner(self, valor: str, sub: str | None = None) -> None:
        self._valor.setText(valor)
        if sub is not None:
            self._sub.setText(sub)

    def mouseReleaseEvent(self, e) -> None:
        super().mouseReleaseEvent(e)
        if self.ir_a and self.rect().contains(e.position().toPoint()):
            self.clic.emit()


class PaginaInicio(PaginaBase):
    titulo = "Inicio"
    proposito = ("Lo vendido hoy, lo que te deben y lo que se está por acabar. "
                 "Toca cualquier tarjeta para ir a su apartado.")
    refresca_siempre = True

    #: la ventana principal conecta esto a su navegación
    navegar = Signal(str)

    def __init__(self, servicio):
        super().__init__(servicio)

        # ---- botón grande ----
        self._btn_vender = QPushButton("VENDER")
        self._btn_vender.setObjectName("botonGrande")
        self._btn_vender.setMinimumHeight(58)
        self._btn_vender.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_vender.clicked.connect(lambda: self.navegar.emit("vender"))
        self.contenido.addWidget(self._btn_vender)

        # ---- tres cifras ----
        cifras = QHBoxLayout()
        cifras.setSpacing(14)
        self._t_hoy = _Tarjeta("Vendido hoy", "vender")
        self._t_deben = _Tarjeta("Te deben", "fiado")
        self._t_acabar = _Tarjeta("Productos por acabarse", "inventario")
        for t in (self._t_hoy, self._t_deben, self._t_acabar):
            t.setFixedHeight(108)
            t.clic.connect(lambda _=False, w=t: self.navegar.emit(w.ir_a))
            cifras.addWidget(t)
        self.contenido.addLayout(cifras)

        # ---- necesita tu atención + últimas ventas ----
        grid = QGridLayout()
        grid.setSpacing(14)

        self._atencion_caja = QFrame()
        self._atencion_caja.setObjectName("tarjeta")
        self._atencion_caja.setMinimumHeight(230)
        av = QVBoxLayout(self._atencion_caja)
        av.setContentsMargins(18, 16, 18, 16)
        titulo_a = QLabel("Necesita tu atención")
        titulo_a.setObjectName("seccionTitulo")
        av.addWidget(titulo_a)
        av.addSpacing(4)
        self._atencion = QVBoxLayout()
        self._atencion.setSpacing(2)
        av.addLayout(self._atencion)
        av.addStretch(1)
        grid.addWidget(self._atencion_caja, 0, 0)

        ventas_caja = QFrame()
        ventas_caja.setObjectName("tarjeta")
        vv = QVBoxLayout(ventas_caja)
        vv.setContentsMargins(18, 16, 18, 16)
        t_v = QLabel("Últimas ventas de hoy")
        t_v.setObjectName("seccionTitulo")
        vv.addWidget(t_v)
        vv.addSpacing(4)
        self._ultimas = TablaLista(
            [
                Columna("N.º", "numero", ancho=70),
                Columna("Cliente", "contraparte", estirar=True),
                Columna("Total", "total", formato=pesos, alinear_derecha=True),
            ],
            placeholder="",
        )
        self._ultimas.busqueda.hide()
        self._ultimas.contador.hide()
        vv.addWidget(self._ultimas)
        self._sin_ventas = QLabel("Todavía no has vendido nada hoy.")
        self._sin_ventas.setObjectName("ayuda")
        vv.addWidget(self._sin_ventas)
        grid.addWidget(ventas_caja, 0, 1)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        self.contenido.addLayout(grid)
        self.contenido.addStretch(1)

    # ------------------------------------------------------------------ datos

    def refrescar(self) -> None:
        self.servicio.ejecutar(_cargar_inicio,
                               al_terminar=self._pintar,
                               al_fallar=lambda m: None)

    def _pintar(self, d: dict) -> None:
        r = d["resumen"]
        self._t_hoy.poner(pesos(r["ventas_hoy"]["monto"]),
                          f"{r['ventas_hoy']['cantidad']} ventas hoy")
        self._t_deben.poner(pesos(r["deudas_pendientes"]["monto"]),
                            f"{r['deudas_pendientes']['clientes']} clientes")
        self._t_acabar.poner(str(d["bajos"]),
                             "por debajo de su mínimo" if d["bajos"] else "todo con stock")

        # limpiar y repintar la lista de atención
        while self._atencion.count():
            w = self._atencion.takeAt(0).widget()
            if w:
                w.deleteLater()

        filas = d["atencion"]
        if not filas:
            ok = QLabel("Todo en orden. Nada urgente ahora mismo.")
            ok.setObjectName("ayuda")
            self._atencion.addWidget(ok)
        for f in filas[:6]:
            self._atencion.addWidget(self._fila_atencion(f))

        hay_ventas = bool(d["ventas_hoy"])
        self._ultimas.setVisible(hay_ventas)
        self._sin_ventas.setVisible(not hay_ventas)
        self._ultimas.cargar(d["ventas_hoy"])

    def _fila_atencion(self, f: dict) -> QWidget:
        w = QWidget()
        fila = QHBoxLayout(w)
        fila.setContentsMargins(0, 4, 0, 4)
        lbl = QLabel(f["texto"])
        lbl.setWordWrap(True)
        fila.addWidget(lbl, 1)
        b = QPushButton(f["accion"])
        b.setObjectName("enlace")
        b.clicked.connect(lambda: self.navegar.emit(f["ir_a"]))
        fila.addWidget(b)
        return w


def _cargar_inicio() -> dict:
    """Todo en un hilo, una sola pasada."""
    from controllers.configuracion_controller import dias_plazo_fiado
    from controllers.recibo_controller import ReciboController
    from database.db import SessionLocal
    from datetime import date
    from utils.bloqueo_clientes import clientes_bloqueados

    dc = DashboardController()
    resumen = dc.resumen()
    bajo_stock = dc.productos_bajo_stock()

    with SessionLocal() as session:
        bloqueados = clientes_bloqueados(session, dias_plazo_fiado(session))

    atencion = []
    if bloqueados:
        atencion.append({
            "texto": f"{len(bloqueados)} cliente(s) con plazo vencido — no se les puede fiar.",
            "accion": "Cobrar", "ir_a": "fiado",
        })
    for p in bajo_stock[:5]:
        atencion.append({
            "texto": f"«{p['nombre']}» está por acabarse (quedan {p['stock_actual']:g}).",
            "accion": "Ver", "ir_a": "inventario",
        })

    hoy = date.today().isoformat()
    ventas_hoy = ReciboController().listar({"desde": hoy, "hasta": hoy, "tipo": "venta"})

    return {
        "resumen": resumen,
        "bajos": len(bajo_stock),
        "atencion": atencion,
        "ventas_hoy": ventas_hoy,
    }
