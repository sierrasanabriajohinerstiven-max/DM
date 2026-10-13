"""Arranque de la QApplication para la interfaz nativa.

Es lo que en la app vieja hacía la segunda mitad de `main.py`, pero SIN
QtWebEngine ni los apaños de GPU: la pantalla que se toca ahora es nativa, y el
parpadeo era propio del compositor de Chromium. (Si al probar en algún equipo
apareciera parpadeo en widgets nativos —no debería—, la palanca sería
`QApplication.setAttribute(Qt.AA_UseSoftwareOpenGL)` antes de crear la app.)

El QWebEngineView oculto para imprimir PDF (Fase 1.4) se añadirá en su propio
módulo y solo se instancia al imprimir, nunca se muestra.
"""

from __future__ import annotations

import logging
import os
import sys

# QtWebEngine solo se usa para generar el PDF/impresión de las facturas, en una
# vista OCULTA. Para eso hacen falta dos cosas antes de crear la QApplication:
#   - los flags de Chromium (se leen una sola vez, al arrancar su motor);
#   - AA_ShareOpenGLContexts (QtWebEngine lo exige aunque la vista no se muestre).
# La pantalla que se toca es nativa, así que NO se activa AA_UseSoftwareOpenGL:
# el parpadeo era del compositor en pantalla de Chromium, y aquí no hay.
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu")

from PySide6.QtCore import Qt, QLibraryInfo, QLocale, QTranslator
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)

from interfaz import tema
from utils.recursos import ruta_recurso

log = logging.getLogger("dm.ui")

ICONO_PATH = ruta_recurso("assets", "icono.ico")


def _forzar_icono_barra_tareas() -> None:
    # En Windows, sin esto la barra de tareas agrupa por python.exe y muestra
    # su icono por defecto en vez del de DM.
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("DM.App")


def _instalar_traduccion_qt(app: QApplication) -> None:
    # Sin esto, los botones de los diálogos estándar (QMessageBox.question,
    # QFileDialog, etc.) salen en inglés ("Yes"/"No"): Qt trae sus propias
    # traducciones pero no las carga solo.
    traductor = QTranslator(app)
    ruta = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    if traductor.load(QLocale(QLocale.Language.Spanish), "qtbase", "_", ruta):
        app.installTranslator(traductor)
    else:
        log.warning("No se pudo cargar la traducción de Qt al español (ruta: %s)", ruta)


def arrancar() -> int:
    """Crea la QApplication, aplica el tema, abre la ventana y entra al bucle.

    No hay login: DM es de uso propio, en un solo computador y para una sola
    persona. La cuenta de acceso que traía la app vieja se quitó.
    """
    _forzar_icono_barra_tareas()

    app = QApplication(sys.argv)
    _instalar_traduccion_qt(app)
    app.setOrganizationName("DM")
    app.setApplicationName("DM")
    app.setApplicationDisplayName("DM")
    app.setWindowIcon(QIcon(str(ICONO_PATH)))

    tema.aplicar(app)

    from interfaz.ventana_principal import VentanaPrincipal

    ventana = VentanaPrincipal()
    ventana.showMaximized()

    return app.exec()
