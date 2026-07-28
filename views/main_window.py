from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QIcon
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QMainWindow, QVBoxLayout, QWidget

from utils.tema_ventana import aplicar_barra_titulo_azul
from views.app_bridge import AppBridge

WEB_DIR = Path(__file__).resolve().parent.parent / "assets" / "web"
ICONO_PATH = Path(__file__).resolve().parent.parent / "assets" / "icono.ico"


class MainWindow(QMainWindow):
    def __init__(self, usuario):
        super().__init__()
        self.usuario = usuario
        self.setWindowTitle(f"Bluss - {usuario.identificacion} ({usuario.rol.value})")
        self.setWindowIcon(QIcon(str(ICONO_PATH)))
        self.resize(1280, 800)
        self.setMinimumSize(1024, 680)
        aplicar_barra_titulo_azul(self)

        self.bridge = AppBridge(usuario)
        self.channel = QWebChannel()
        self.channel.registerObject("bridge", self.bridge)

        self.view = QWebEngineView()
        self.view.page().setWebChannel(self.channel)
        self.view.load(QUrl.fromLocalFile(str(WEB_DIR / "dashboard.html")))

        contenedor = QWidget()
        layout = QVBoxLayout(contenedor)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.view)
        self.setCentralWidget(contenedor)
