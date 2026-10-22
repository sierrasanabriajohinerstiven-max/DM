"""Inicio — la foto del negocio de un vistazo.

Lo primero: un botón grande para vender. Después, tres cifras (lo vendido hoy,
lo que te deben, lo que se está por acabar) que llevan a su apartado. Y una
lista corta de lo que necesita tu atención.  (Plan §8.3.)
"""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter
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
from interfaz.widgets.baldosa import Baldosa, fila_titulo
from interfaz.paginas.base import PaginaBase
from interfaz.util import pesos
from interfaz.widgets.tabla import Columna, TablaLista


class _MiniBarras(QWidget):
    """Una barra por día del mes hasta hoy: alto proporcional a lo vendido, con
    el número del día debajo. Los días sin venta se ven como una rayita en la
    base para que se note que el día ya pasó."""

    def __init__(self):
        super().__init__()
        self._valores: list[float] = []
        self.setMinimumHeight(120)

    def poner(self, valores: list[float]) -> None:
        self._valores = list(valores)
        self.update()

    def paintEvent(self, _e) -> None:
        from PySide6.QtGui import QFont

        if not self._valores:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        n = len(self._valores)
        tope = max(self._valores) or 1.0
        base_y = self.height() - 18          # sitio para el número del día
        util = base_y - 6
        ancho_celda = self.width() / n
        ancho_barra = min(34.0, max(4.0, ancho_celda - 4))

        fuente = QFont(); fuente.setPointSize(7)
        p.setFont(fuente)

        # línea de base
        p.setPen(QColor(tema.BORDE_FUERTE))
        p.drawLine(0, base_y, self.width(), base_y)
        p.setPen(Qt.PenStyle.NoPen)

        for i, v in enumerate(self._valores):
            cx = ancho_celda * (i + 0.5)
            x = cx - ancho_barra / 2
            h = max(2.0, (v / tope) * util) if v > 0 else 2.0
            es_hoy = i == n - 1
            p.setBrush(QColor(tema.MARCA_BRILLO) if es_hoy
                       else QColor(tema.MARCA) if v > 0 else QColor(tema.BORDE_FUERTE))
            p.drawRoundedRect(QRectF(x, base_y - h, ancho_barra, h), 2, 2)
            # número del día: todos si caben, si no uno de cada 3
            if ancho_celda >= 22 or i % 3 == 0 or es_hoy:
                p.setPen(QColor(tema.MARCA_BRILLO if es_hoy else tema.TEXTO_TENUE))
                p.drawText(QRectF(cx - ancho_celda / 2, base_y + 3, ancho_celda, 14),
                           int(Qt.AlignmentFlag.AlignHCenter), str(i + 1))
                p.setPen(Qt.PenStyle.NoPen)
        p.end()


class _Tarjeta(QFrame):
    """Una cifra grande con su etiqueta. Toda la tarjeta es un enlace."""

    clic = Signal()

    def __init__(self, etiqueta: str, ir_a: str = "", icono: str = ""):
        super().__init__()
        self.ir_a = ir_a
        if ir_a:
            self.setObjectName("tarjetaLink")
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        else:
            self.setObjectName("tarjeta")
        fila = QHBoxLayout(self)
        fila.setContentsMargins(20, 18, 18, 18)
        textos = QVBoxLayout()
        self._valor = QLabel("—")
        self._valor.setObjectName("cifra")
        self._sub = QLabel(etiqueta)
        self._sub.setObjectName("subtitulo")
        textos.addWidget(self._valor)
        textos.addWidget(self._sub)
        fila.addLayout(textos, 1)
        if icono:
            fila.addWidget(Baldosa(icono, 46), 0, Qt.AlignmentFlag.AlignTop)

    def poner(self, valor: str, sub: str | None = None) -> None:
        self._valor.setText(valor)
        if sub is not None:
            self._sub.setText(sub)

    def mouseReleaseEvent(self, e) -> None:
        super().mouseReleaseEvent(e)
        if self.ir_a and self.rect().contains(e.position().toPoint()):
            self.clic.emit()


class PaginaInicio(PaginaBase):
    icono = "inicio"
    titulo = "Inicio"
    proposito = ("Lo vendido hoy, lo que te deben y lo que se está por acabar. "
                 "Toca cualquier tarjeta para ir a su apartado.")
    refresca_siempre = True
    contenido_con_scroll = True

    #: la ventana principal conecta esto a su navegación
    navegar = Signal(str)

    def __init__(self, servicio):
        super().__init__(servicio)

        # ---- botón grande ----
        self._btn_vender = QPushButton("VENDER")
        self._btn_vender.setObjectName("botonVender")
        self._btn_vender.setMinimumHeight(58)
        self._btn_vender.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_vender.clicked.connect(lambda: self.navegar.emit("vender"))
        self.contenido.addWidget(self._btn_vender)

        # ---- tres cifras ----
        cifras = QHBoxLayout()
        cifras.setSpacing(14)
        self._t_hoy = _Tarjeta("Vendido hoy", "vender", "dinero")
        self._t_deben = _Tarjeta("Te deben", "fiado", "fiado")
        self._t_acabar = _Tarjeta("Productos por acabarse", "inventario", "inventario")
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
        self._atencion_caja.setMinimumHeight(190)
        av = QVBoxLayout(self._atencion_caja)
        av.setContentsMargins(18, 16, 18, 16)
        av.addLayout(fila_titulo("alerta", "Necesita tu atención"))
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
        vv.addLayout(fila_titulo("facturas", "Últimas ventas de hoy"))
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

        # ---- resumen del mes ----
        mes_caja = QFrame()
        mes_caja.setObjectName("tarjeta")
        mc = QVBoxLayout(mes_caja)
        mc.setContentsMargins(18, 16, 18, 16)
        mc.setSpacing(10)
        cab_mes = QHBoxLayout()
        cab_mes.addLayout(fila_titulo("tendencia", "Este mes"))
        cab_mes.addStretch(1)
        self._mes_cifras = QLabel("—")
        self._mes_cifras.setObjectName("subtitulo")
        cab_mes.addWidget(self._mes_cifras)
        mc.addLayout(cab_mes)

        cuerpo_mes = QHBoxLayout()
        cuerpo_mes.setSpacing(24)

        top_col = QVBoxLayout()
        top_col.setSpacing(2)
        top_tit = QLabel("Lo que más se vende")
        top_tit.setObjectName("ayuda")
        top_col.addWidget(top_tit)
        self._mes_top = QVBoxLayout()
        self._mes_top.setSpacing(3)
        top_col.addLayout(self._mes_top)
        top_col.addStretch(1)
        cuerpo_mes.addLayout(top_col, 3)

        barras_col = QVBoxLayout()
        barras_col.setSpacing(2)
        b_tit = QLabel("Ventas por día")
        b_tit.setObjectName("ayuda")
        barras_col.addWidget(b_tit)
        self._mes_barras = _MiniBarras()
        barras_col.addWidget(self._mes_barras)
        self._mes_pie = QLabel("")
        self._mes_pie.setObjectName("ayuda")
        barras_col.addWidget(self._mes_pie)
        cuerpo_mes.addLayout(barras_col, 4)

        mc.addLayout(cuerpo_mes)
        self.contenido.addWidget(mes_caja)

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

        # resumen del mes
        mes = r["ventas_mes"]
        chispa = [v["monto"] for v in r.get("chispa_mes", [])]
        self._mes_cifras.setText(
            f"{pesos(mes['monto'])} facturado  ·  {pesos(r['dinero_recaudado_mes'])} recibido")
        self._mes_barras.poner(chispa)
        if chispa:
            self._mes_pie.setText(
                f"{mes['cantidad']} ventas este mes  ·  mejor día: {pesos(max(chispa))}")
        else:
            self._mes_pie.setText("Aún no hay ventas este mes.")

        while self._mes_top.count():
            w = self._mes_top.takeAt(0).widget()
            if w:
                w.deleteLater()
        top = d.get("top_mes", [])
        if not top:
            vacio = QLabel("Todavía nada.")
            vacio.setObjectName("ayuda")
            self._mes_top.addWidget(vacio)
        for i, p in enumerate(top, start=1):
            fila = QLabel(f"{i}.  {p['nombre']}   ·   {pesos(p['monto'])}")
            self._mes_top.addWidget(fila)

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
        "top_mes": dc.productos_mas_vendidos(limite=4),
    }
