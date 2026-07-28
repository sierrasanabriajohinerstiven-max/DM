from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QMainWindow, QWidget, QVBoxLayout, QTableWidget, QTableWidgetItem, QHeaderView

from controllers.producto_controller import ProductoController
from views.widgets.producto_form import ProductoForm
from utils.tema_ventana import aplicar_barra_titulo_azul

ICONO_PATH = Path(__file__).resolve().parent.parent / "assets" / "icono.ico"


class MainWindow(QMainWindow):
    def __init__(self, usuario):
        super().__init__()
        self.usuario = usuario
        self.setWindowTitle(f"Bluss - {usuario.identificacion} ({usuario.rol.value})")
        self.setWindowIcon(QIcon(str(ICONO_PATH)))
        self.resize(700, 450)
        aplicar_barra_titulo_azul(self)

        self.controller = ProductoController()

        self.tabla = QTableWidget(0, 4)
        self.tabla.setHorizontalHeaderLabels(["Nombre", "Precio", "Stock", "Peso neto (g)"])
        self.tabla.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)

        self.formulario = ProductoForm(on_submit=self._agregar_producto)

        contenedor = QWidget()
        layout = QVBoxLayout(contenedor)
        layout.addWidget(self.formulario)
        layout.addWidget(self.tabla)
        self.setCentralWidget(contenedor)

        self._cargar_productos()

    def _cargar_productos(self):
        productos = self.controller.listar()
        self.tabla.setRowCount(0)
        for producto in productos:
            fila = self.tabla.rowCount()
            self.tabla.insertRow(fila)
            self.tabla.setItem(fila, 0, QTableWidgetItem(producto.nombre))
            self.tabla.setItem(fila, 1, QTableWidgetItem(f"{producto.precio:.2f}"))
            self.tabla.setItem(fila, 2, QTableWidgetItem(str(producto.stock)))
            self.tabla.setItem(fila, 3, QTableWidgetItem(f"{producto.peso_neto_gramos:.1f}"))

    def _agregar_producto(self, nombre: str, precio: float, stock: int, peso_neto_gramos: float):
        self.controller.crear(nombre, precio, stock, peso_neto_gramos)
        self._cargar_productos()
