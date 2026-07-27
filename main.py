import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from database.db import init_db
from views.login_window import LoginWindow

ICONO_PATH = Path(__file__).resolve().parent / "assets" / "icono.ico"


def _forzar_icono_barra_tareas():
    # En Windows, sin esto la barra de tareas agrupa por python.exe y muestra su icono por defecto.
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Bluss.App")


def main():
    _forzar_icono_barra_tareas()
    init_db()

    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon(str(ICONO_PATH)))

    ventana = LoginWindow()
    ventana.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
