import json
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, Signal, Slot, QUrl
from PySide6.QtGui import QIcon
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QWidget, QVBoxLayout

from controllers.auth_controller import AuthController
from views.main_window import MainWindow
from utils.tema_ventana import aplicar_barra_titulo_azul, forzar_repintado_webview
from utils.credenciales_guardadas import guardar_credenciales, cargar_credenciales, borrar_credenciales

WEB_DIR = Path(__file__).resolve().parent.parent / "assets" / "web"
ICONO_PATH = Path(__file__).resolve().parent.parent / "assets" / "icono.ico"


class AuthBridge(QObject):
    """Puente entre el JavaScript del login y la lógica de autenticación en Python."""

    loginExitoso = Signal(object)  # emite el Usuario autenticado
    loginFallido = Signal(str)

    def __init__(self, auth_controller: AuthController):
        super().__init__()
        self.auth_controller = auth_controller

    @Slot(result=str)
    def obtenerCredencialesGuardadas(self):
        datos = cargar_credenciales()
        return json.dumps(datos)

    @Slot(str, str, bool)
    def iniciarSesion(self, identificacion: str, password: str, recordar: bool):
        identificacion = identificacion.strip()
        if not identificacion or not password:
            self.loginFallido.emit("Ingresa tu documento y tu contraseña.")
            return

        usuario = self.auth_controller.autenticar(identificacion, password)
        if usuario is None:
            self.loginFallido.emit("Documento o contraseña incorrectos.")
            return

        if recordar:
            guardar_credenciales(identificacion, password)
        else:
            borrar_credenciales()

        self.loginExitoso.emit(usuario)


class LoginWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Bluss")
        self.setWindowIcon(QIcon(str(ICONO_PATH)))
        self.resize(980, 640)
        self.setMinimumSize(820, 560)

        self.main_window: MainWindow | None = None

        self.bridge = AuthBridge(AuthController())
        self.bridge.loginExitoso.connect(self._abrir_main_window)

        self.channel = QWebChannel()
        self.channel.registerObject("bridge", self.bridge)

        self.view = QWebEngineView()
        self.view.page().setWebChannel(self.channel)
        self.view.load(QUrl.fromLocalFile(str(WEB_DIR / "login.html")))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.view)

    def _abrir_main_window(self, usuario):
        self.main_window = MainWindow(usuario)
        self.main_window.showMaximized()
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
