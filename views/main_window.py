from pathlib import Path

from PySide6.QtCore import QEvent, QUrl
from PySide6.QtGui import QIcon
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QMainWindow, QVBoxLayout, QWidget

from utils.tema_ventana import aplicar_barra_titulo_azul, forzar_repintado_webview
from views.app_bridge import AppBridge

WEB_DIR = Path(__file__).resolve().parent.parent / "assets" / "web"
ICONO_PATH = Path(__file__).resolve().parent.parent / "assets" / "icono.ico"


class MainWindow(QMainWindow):
    def __init__(self, usuario):
        super().__init__()
        self.usuario = usuario
        self.setWindowTitle("Bluss")
        self.setWindowIcon(QIcon(str(ICONO_PATH)))
        self.resize(1280, 800)
        self.setMinimumSize(1024, 680)

        self.bridge = AppBridge(usuario)
        self.bridge.cerrarSesion.connect(self._cerrar_sesion)
        self.channel = QWebChannel()
        self.channel.registerObject("bridge", self.bridge)

        self.view = QWebEngineView()
        self.view.page().setWebChannel(self.channel)
        self.view.load(QUrl.fromLocalFile(str(WEB_DIR / "dashboard.html")))
        self.bridge.set_view(self.view)

        contenedor = QWidget()
        layout = QVBoxLayout(contenedor)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.view)
        self.setCentralWidget(contenedor)

        self.login_window = None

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
