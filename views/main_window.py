from pathlib import Path

from PySide6.QtCore import QEvent, QPoint, QUrl, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import QWebEnginePage
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QMainWindow, QMenu, QVBoxLayout, QWidget

from utils.recursos import ruta_recurso
from utils.tema_ventana import aplicar_barra_titulo_azul, forzar_repintado_webview
from views.app_bridge import AppBridge

WEB_DIR = ruta_recurso("assets", "web")
ICONO_PATH = ruta_recurso("assets", "icono.ico")

# Los mismos morados de la aplicacion, escritos aqui porque este menu lo dibuja
# Qt y no la pagina: no puede leer las variables del CSS.
ESTILO_MENU = """
QMenu {
    background: #241d33;
    border: 1.5px solid #3a3050;
    border-radius: 10px;
    padding: 6px;
    color: #ffffff;
    font-size: 13px;
}
QMenu::item {
    padding: 8px 26px 8px 14px;
    border-radius: 7px;
}
QMenu::item:selected {
    background: #8b5cf6;
    color: #ffffff;
}
"""


class MainWindow(QMainWindow):
    def __init__(self, usuario):
        super().__init__()
        self.usuario = usuario
        self.setWindowTitle("Stith")
        self.setWindowIcon(QIcon(str(ICONO_PATH)))
        self.resize(1280, 800)
        self.setMinimumSize(1024, 680)

        self.bridge = AppBridge(usuario)
        self.bridge.cerrarSesion.connect(self._cerrar_sesion)
        self.channel = QWebChannel()
        self.channel.registerObject("bridge", self.bridge)

        self.view = QWebEngineView()
        # Qt trae su propio menu de clic derecho, con opciones de navegador:
        # atras, recargar, guardar pagina y ver codigo fuente. Ninguna tiene
        # sentido aqui y la ultima abre el HTML interno, asi que se reemplaza.
        self.view.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.view.customContextMenuRequested.connect(self._menu_contextual)
        self.view.page().setWebChannel(self.channel)
        # Sin esto Qt niega la camara por defecto en cuanto la pagina la pide
        # (getUserMedia): el escaneo de codigo de barras se queda pidiendo
        # permiso para siempre. Es contenido propio cargado de disco, no una
        # pagina externa, asi que conceder de una vez es seguro.
        self.view.page().featurePermissionRequested.connect(self._conceder_permiso)
        self.view.load(QUrl.fromLocalFile(str(WEB_DIR / "dashboard.html")))
        self.bridge.set_view(self.view)

        contenedor = QWidget()
        layout = QVBoxLayout(contenedor)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.view)
        self.setCentralWidget(contenedor)

        self.login_window = None

    def crear_menu_contextual(self) -> QMenu:
        """Un solo Actualizar: es lo unico que hace falta del clic derecho.

        Va aparte de mostrarlo para poder revisarlo sin abrir el menu, que al
        desplegarse bloquea hasta que alguien elige.
        """
        menu = QMenu(self.view)
        menu.setStyleSheet(ESTILO_MENU)
        menu.addAction("Actualizar", self.view.reload)
        return menu

    def _menu_contextual(self, punto: QPoint):
        self.crear_menu_contextual().exec(self.view.mapToGlobal(punto))

    def _conceder_permiso(self, origen, funcion):
        self.view.page().setFeaturePermission(
            origen, funcion, QWebEnginePage.PermissionPolicy.PermissionGrantedByUser
        )

    def _cerrar_sesion(self):
        from views.login_window import LoginWindow

        self.login_window = LoginWindow()
        self.login_window.showMaximized()
        self.close()

    def showEvent(self, event):
        # Aqui y no en __init__: al mostrarse, Qt recrea la ventana nativa y el
        # color puesto sobre el handle anterior se pierde (barra negra).
        super().showEvent(event)
        aplicar_barra_titulo_azul(self)

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange:
            forzar_repintado_webview(self.view)
            # Maximizar o restaurar tambien puede rehacer la ventana nativa.
            aplicar_barra_titulo_azul(self)
