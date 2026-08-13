import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWebEngineCore import QWebEngineProfile
from PySide6.QtWidgets import QApplication

from database.db import init_db
from utils.recursos import ruta_recurso
from views.login_window import LoginWindow

ICONO_PATH = ruta_recurso("assets", "icono.ico")


def _forzar_icono_barra_tareas():
    # En Windows, sin esto la barra de tareas agrupa por python.exe y muestra su icono por defecto.
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Bluss.App")


def main():
    _forzar_icono_barra_tareas()
    init_db()

    # La aplicacion no tiene registro: sin esto, una base recien creada o
    # restaurada de antes de que existieran las cuentas deja al dueno fuera,
    # con la terminal como unica salida.
    try:
        from controllers.usuario_semilla import asegurar_usuario_semilla

        if asegurar_usuario_semilla():
            print("Usuario de acceso creado.")
    except Exception as e:  # noqa: BLE001
        print(f"No se pudo asegurar el usuario de acceso: {e}")

    # Una copia por dia, apenas se abre el programa. Va aqui y no en un boton
    # para que el respaldo no dependa de que alguien se acuerde de hacerlo.
    # Si falla no se interrumpe el arranque: sin base no se puede trabajar,
    # sin copia de hoy si.
    try:
        from controllers.backup_controller import BackupController

        BackupController().crear_automatica_del_dia()
    except Exception as e:  # noqa: BLE001
        print(f"No se pudo crear la copia de seguridad automática: {e}")

    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon(str(ICONO_PATH)))

    # Los archivos de assets/web se cargan con file://; sin esto QtWebEngine puede
    # servir una version en cache y no reflejar cambios recientes al reiniciar la app.
    QWebEngineProfile.defaultProfile().setHttpCacheType(QWebEngineProfile.HttpCacheType.NoCache)

    ventana = LoginWindow()
    ventana.showMaximized()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
