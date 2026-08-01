import json

from PySide6.QtCore import QObject, Signal, Slot

from controllers.dashboard_controller import DashboardController
from controllers.producto_controller import ProductoController


class AppBridge(QObject):
    """Puente entre el shell de la aplicación (HTML/JS) y los controllers de Python."""

    cerrarSesion = Signal()

    def __init__(self, usuario):
        super().__init__()
        self.usuario = usuario
        self.dashboard_controller = DashboardController()
        self.producto_controller = ProductoController()

    @Slot()
    def solicitarCerrarSesion(self):
        self.cerrarSesion.emit()

    @Slot(result=str)
    def obtenerUsuario(self):
        return json.dumps(
            {
                "identificacion": self.usuario.identificacion,
                "rol": self.usuario.rol.value,
            }
        )

    @Slot(result=str)
    def obtenerResumenDashboard(self):
        return json.dumps(self.dashboard_controller.resumen())

    @Slot(result=str)
    def obtenerProductosBajoStock(self):
        return json.dumps(self.dashboard_controller.productos_bajo_stock())

    @Slot(result=str)
    def obtenerUltimasAsignaciones(self):
        return json.dumps(self.dashboard_controller.ultimas_asignaciones())

    @Slot(result=str)
    def obtenerDeudasPorCobrar(self):
        return json.dumps(self.dashboard_controller.deudas_por_cobrar())

    @Slot(result=str)
    def obtenerActividadVendedores(self):
        return json.dumps(self.dashboard_controller.actividad_vendedores())

    @Slot(result=str)
    def listarProductos(self):
        productos = self.producto_controller.listar()
        return json.dumps(
            [
                {
                    "id": p.id,
                    "nombre": p.nombre,
                    "precio": p.precio,
                    "stock": p.stock,
                    "cantidad_medida": p.cantidad_medida,
                    "unidad_medida": p.unidad_medida.value,
                }
                for p in productos
            ]
        )

    @Slot(str, float, int, float, str)
    def crearProducto(self, nombre, precio, stock, cantidad_medida, unidad_medida):
        self.producto_controller.crear(nombre, precio, stock, cantidad_medida, unidad_medida)

    @Slot(int, str, float, int, float, str)
    def editarProducto(self, producto_id, nombre, precio, stock, cantidad_medida, unidad_medida):
        self.producto_controller.editar(
            producto_id, nombre, precio, stock, cantidad_medida, unidad_medida
        )

    @Slot(int)
    def eliminarProducto(self, producto_id):
        self.producto_controller.eliminar(producto_id)
