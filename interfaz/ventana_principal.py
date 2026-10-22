"""La ventana de trabajo: barra lateral + una página por apartado.

Fase 1: todas las páginas son marcadores que solo prueban que la tubería llega
a la base real. En la Fase 3 se van reemplazando una por una.
"""

from __future__ import annotations

import logging

from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtGui import QIcon, QKeySequence, QShortcut
from shiboken6 import isValid
from PySide6.QtWidgets import QApplication, QHBoxLayout, QMainWindow, QStackedWidget, QWidget

from interfaz import avisos as _avisos
from interfaz import tema
from interfaz.barra_lateral import BarraLateral
from interfaz.paginas.marcador import PaginaMarcador
from interfaz.servicio_datos import ServicioDatos
from interfaz.widgets.aviso import GestorAvisos
from utils.recursos import ruta_recurso
from utils.tema_ventana import animaciones_de_ventana, aplicar_barra_titulo_azul

log = logging.getLogger("dm.ui")

ICONO_PATH = ruta_recurso("assets", "icono.ico")


class VentanaPrincipal(QMainWindow):
    def __init__(self):
        super().__init__()
        self.servicio = ServicioDatos(self)

        self.setWindowTitle("DM")
        self.setWindowIcon(QIcon(str(ICONO_PATH)))
        self.resize(1180, 760)
        self.setMinimumSize(1000, 640)

        central = QWidget()
        central.setObjectName("lienzo")
        fila = QHBoxLayout(central)
        fila.setContentsMargins(0, 0, 0, 0)
        fila.setSpacing(0)

        self.barra = BarraLateral()
        self.barra.navego.connect(self.mostrar)
        fila.addWidget(self.barra)

        self.paginas = QStackedWidget()
        fila.addWidget(self.paginas, 1)
        self.setCentralWidget(central)

        self._por_id: dict[str, int] = {}
        self._construir_paginas()

        # ---- atajos de teclado ----
        # Ctrl+N: "nuevo" en la pantalla que esté abierta (Inventario, Clientes).
        atajo_nuevo = QShortcut(QKeySequence.StandardKey.New, self)
        atajo_nuevo.activated.connect(self._nuevo_en_pagina_actual)

        # ---- avisos ----
        self._gestor_avisos = GestorAvisos(self)
        self._timer_avisos = QTimer(self)
        self._timer_avisos.setInterval(90_000)   # revisa cada minuto y medio
        self._timer_avisos.timeout.connect(self.refrescar_avisos)
        self._timer_avisos.start()

        self.mostrar("inicio")
        self.refrescar_avisos()

    # ------------------------------------------------------------------ avisos

    def avisar(self, texto: str, tipo: str = "ok") -> None:
        """Toast abajo a la derecha. Lo llaman las pantallas con
        `self.window().avisar(...)`."""
        self._gestor_avisos.avisar(texto, tipo)

    def refrescar_avisos(self) -> None:
        self.servicio.ejecutar(
            _avisos.recolectar,
            al_terminar=self.barra.campana.actualizar,
            al_fallar=lambda _m: None,
        )

    # ------------------------------------------------------------------ páginas

    def _construir_paginas(self) -> None:
        """Cada apartado: su pantalla real si ya está, o un marcador que al menos
        prueba que su controller responde a través del servicio."""
        from controllers.dashboard_controller import DashboardController
        from controllers.producto_controller import ProductoController
        from controllers.cliente_controller import ClienteController
        from controllers.deuda_controller import DeudaController
        from controllers.recibo_controller import ReciboController
        from controllers.historial_controller import HistorialController
        from controllers.backup_controller import BackupController

        from interfaz.paginas.inicio import PaginaInicio
        from interfaz.paginas.vender import PaginaVender
        from interfaz.paginas.inventario import PaginaInventario
        from interfaz.paginas.clientes import PaginaClientes
        from interfaz.paginas.fiado import PaginaFiado
        from interfaz.paginas.facturas import PaginaFacturas
        from interfaz.paginas.caja import PaginaCaja
        from interfaz.paginas.pedidos import PaginaPedidos
        from interfaz.paginas.historial import PaginaHistorial
        from interfaz.paginas.configuracion import PaginaConfiguracion

        # id -> clase de página real (recibe solo `servicio`). El resto: marcador.
        REALES = {
            "inicio": PaginaInicio,
            "vender": PaginaVender,
            "inventario": PaginaInventario,
            "clientes": PaginaClientes,
            "fiado": PaginaFiado,
            "facturas": PaginaFacturas,
            "caja": PaginaCaja,
            "pedidos": PaginaPedidos,
            "historial": PaginaHistorial,
            "configuracion": PaginaConfiguracion,
        }

        def _fmt_pesos(v) -> str:
            return f"${float(v or 0):,.0f}".replace(",", ".")

        specs = [
            dict(
                id="inicio", titulo="Inicio",
                proposito="La foto de tu negocio de un vistazo: lo que vendiste hoy, "
                          "lo que te deben y lo que se está por acabar.",
                consulta=lambda: DashboardController().resumen(),
                describir=lambda r: f"Vendido hoy: {_fmt_pesos(r['ventas_hoy']['monto'])}",
            ),
            dict(
                id="vender", titulo="Vender",
                proposito="Arma la venta producto por producto, cobra en efectivo o "
                          "transferencia, y lo que quede sin pagar se anota como fiado.",
                consulta=lambda: ProductoController().listar(),
                describir=lambda ps: f"{sum(1 for p in ps if p.stock > 0)} productos con stock para vender",
            ),
            dict(
                id="inventario", titulo="Inventario",
                proposito="Tu catálogo de productos con su precio y sus existencias. "
                          "El stock no se edita a mano: entra con un ingreso y se corrige con un ajuste.",
                consulta=lambda: ProductoController().listar_dict(),
                describir=lambda ps: f"{len(ps)} productos en la base",
            ),
            dict(
                id="clientes", titulo="Clientes",
                proposito="Tu libreta de clientes. Solo hace falta registrar a alguien "
                          "cuando va a quedar debiendo o hay que llevarle el pedido.",
                consulta=lambda: ClienteController().listar(),
                describir=lambda cs: f"{len(cs)} clientes registrados",
            ),
            dict(
                id="fiado", titulo="Fiado",
                proposito="Lo que te deben tus clientes y el registro de cuando te pagan. "
                          "A quien tiene plazos vencidos no lo deja fiar hasta que abone.",
                consulta=lambda: DeudaController().listar_deudores(),
                describir=lambda ds: (
                    f"{len(ds)} clientes deben "
                    f"{_fmt_pesos(sum(d['monto'] for d in ds))}"
                ),
            ),
            dict(
                id="facturas", titulo="Facturas",
                proposito="El libro de todos los recibos: ventas y abonos, con una "
                          "misma numeración. Se pueden reimprimir o exportar a PDF.",
                consulta=lambda: ReciboController().listar({}),
                describir=lambda rs: f"{len(rs)} recibos emitidos",
            ),
            dict(
                id="caja", titulo="Caja",
                proposito="Tu libreta del dinero: lo que entra y lo que sale, aparte "
                          "de las ventas. La app lleva el saldo.",
                consulta=lambda: {},        # la pantalla real está en REALES
                describir=lambda _r: "",
            ),
            dict(
                id="pedidos", titulo="Pedidos",
                proposito="Tu libreta de encargos: lo que hay que comprar para surtir "
                          "y lo que pidieron las tiendas.",
                consulta=lambda: {},
                describir=lambda _r: "",
            ),
            dict(
                id="historial", titulo="Historial",
                proposito="Todo lo que ha pasado: cada venta, abono, ingreso y ajuste, "
                          "con su fecha. Solo para consultar.",
                consulta=lambda: HistorialController().listar(),
                describir=lambda hs: f"{len(hs)} acciones registradas",
            ),
            dict(
                id="configuracion", titulo="Configuración",
                proposito="Copias de seguridad de tus datos: crear, restaurar y llevarlas "
                          "a otro computador.",
                consulta=lambda: BackupController().resumen(),
                describir=lambda r: (
                    f"{r['total']} copias · última: {r['ultima'] or 'ninguna'}"
                ),
            ),
        ]

        for spec in specs:
            clase_real = REALES.get(spec["id"])
            if clase_real is not None:
                pagina = clase_real(self.servicio)
                if hasattr(pagina, "navegar"):
                    pagina.navegar.connect(self.mostrar)
            else:
                pagina = PaginaMarcador(
                    self.servicio,
                    titulo=spec["titulo"],
                    proposito=spec["proposito"],
                    consulta=spec["consulta"],
                    describir=spec["describir"],
                )
            indice = self.paginas.addWidget(pagina)
            self._por_id[spec["id"]] = indice

    # --------------------------------------------------------------- atajos

    def _nuevo_en_pagina_actual(self) -> None:
        pagina = self.paginas.currentWidget()
        if hasattr(pagina, "accion_nueva"):
            pagina.accion_nueva()

    # --------------------------------------------------------------- apariencia

    _vigente = None          # la ventana en uso tras un cambio de apariencia (para que nadie la recoja)

    def aplicar_apariencia(self, modo: str) -> None:
        """Cambia entre claro y oscuro AHORA, sin cerrar DM: recalcula los colores, vuelve a poner la
        hoja de estilo y abre una ventana nueva (con los colores nuevos) en el mismo apartado y lugar."""
        tema.guardar_modo(modo)
        tema.recargar(modo)
        app = QApplication.instance()
        tema.aplicar(app)
        actual = next((i for i, k in self._por_id.items() if k == self.paginas.currentIndex()), "inicio")
        nueva = VentanaPrincipal()
        nueva.setGeometry(self.geometry())
        nueva._sin_animaciones = True            # que no crezca desde pequeña ni se vea como un fantasma
        animaciones_de_ventana(nueva, False)
        animaciones_de_ventana(self, False)
        if self.isMaximized():
            nueva.showMaximized()
        else:
            nueva.show()
        nueva.mostrar(actual)
        nueva.avisar("Apariencia cambiada.", "ok")
        VentanaPrincipal._vigente = nueva
        self.setWindowOpacity(0.0)
        self.hide()
        # Qt la destruye en el hilo de la interfaz al cerrarla. Si no, quedaba como basura de Python y el
        # recolector la liberaba desde un hilo de fondo: cierre fatal de la aplicación.
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        QTimer.singleShot(0, self.close)         # no se cierra desde el clic de uno de sus propios botones
        QTimer.singleShot(800, lambda: nueva._volver_a_animar() if isValid(nueva) else None)

    # --------------------------------------------------------------- navegación

    def mostrar(self, id_apartado: str) -> None:
        indice = self._por_id.get(id_apartado)
        if indice is None:
            log.warning("Apartado desconocido: %s", id_apartado)
            return
        self.paginas.setCurrentIndex(indice)
        self.barra.marcar(id_apartado)
        pagina = self.paginas.currentWidget()
        if hasattr(pagina, "al_entrar"):
            pagina.al_entrar()
        # cada vez que se navega, se revisan los avisos (por si una venta o un
        # abono cambió algo)
        if getattr(self, "_gestor_avisos", None) is not None:
            self.refrescar_avisos()

    # ------------------------------------------------------------------ Windows

    _sin_animaciones = False

    def _volver_a_animar(self) -> None:
        self._sin_animaciones = False
        animaciones_de_ventana(self, True)

    def showEvent(self, event: QEvent) -> None:
        # Igual que en la app vieja: al mostrarse, Windows recrea la ventana
        # nativa y el color de la barra de título puesto antes se pierde.
        super().showEvent(event)
        if self._sin_animaciones:
            animaciones_de_ventana(self, False)       # por la misma razón: hay que ponerlo ya con la ventana real
        aplicar_barra_titulo_azul(self, tema.color_barra_titulo_win32(), tema.color_texto_barra_titulo_win32(), tema.OSCURO)

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange:
            aplicar_barra_titulo_azul(self, tema.color_barra_titulo_win32(), tema.color_texto_barra_titulo_win32(), tema.OSCURO)

    def closeEvent(self, event: QEvent) -> None:
        self.servicio.esperar_a_que_termine_todo(3000)
        super().closeEvent(event)
