"""Guion auxiliar de la prueba H13/H14: cambia de apariencia dos veces y suelta basura ciclica desde hilos de fondo.

    python tests/_repro_recoleccion.py sin   # como antes del arreglo: se cae con un fallo nativo
    python tests/_repro_recoleccion.py con   # con el arreglo: termina bien

Con dos cambios seguidos la primera ventana nueva queda sin referencias (basura ciclica de Python). Si el
recolector corre en un hilo de fondo y esa basura incluye widgets de Qt, los destruye desde ahi y el proceso
muere. Con el arreglo Qt destruye la ventana en el hilo principal y el recolector solo corre alli.
"""
import os
import sys
import threading
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import interfaz.app  # noqa: F401,E402  (fija las banderas de Qt antes de crear la aplicacion)
from PySide6.QtCore import Qt, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

app = QApplication(sys.argv)
from interfaz import tema  # noqa: E402

tema.aplicar(app)
from database.db import init_db  # noqa: E402

init_db()
variante = sys.argv[1]
if variante == "sin":                                   # imita el comportamiento de antes
    original = QWidget.setAttribute

    def setAttribute(self, atributo, activo=True):      # noqa: N802
        if atributo == Qt.WidgetAttribute.WA_DeleteOnClose:
            return None
        return original(self, atributo, activo)

    QWidget.setAttribute = setAttribute
else:
    from interfaz.app import recolectar_basura_solo_en_hilo_principal

    recolectar_basura_solo_en_hilo_principal(app)
from interfaz.ventana_principal import VentanaPrincipal  # noqa: E402

primera = VentanaPrincipal()
primera.showMaximized()


class Ciclo:
    def __init__(self):
        self.yo = self


def basura_en_hilo():
    for _ in range(600_000):
        Ciclo()


def cambiar(modo):
    def f():
        ventana = VentanaPrincipal._vigente or primera
        ventana.mostrar("configuracion")
        ventana.paginas.currentWidget()._botones_apariencia[modo].click()
    return f


QTimer.singleShot(1000, cambiar("claro"))
QTimer.singleShot(2200, cambiar("oscuro"))
QTimer.singleShot(3600, lambda: threading.Thread(target=basura_en_hilo).start())
QTimer.singleShot(4300, lambda: threading.Thread(target=basura_en_hilo).start())
QTimer.singleShot(7000, app.quit)
sys.exit(app.exec())
