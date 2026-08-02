import json

from PySide6.QtCore import QObject, Signal, Slot

from controllers.dashboard_controller import DashboardController
from controllers.producto_controller import ProductoController
from controllers.cliente_controller import ClienteController
from controllers.ubicacion_controller import UbicacionController
from controllers.empleado_controller import EmpleadoController


class AppBridge(QObject):
    """Puente entre el shell de la aplicación (HTML/JS) y los controllers de Python."""

    cerrarSesion = Signal()

    def __init__(self, usuario):
        super().__init__()
        self.usuario = usuario
        self.dashboard_controller = DashboardController()
        self.producto_controller = ProductoController()
        self.cliente_controller = ClienteController()
        self.ubicacion_controller = UbicacionController()
        self.empleado_controller = EmpleadoController()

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

    @Slot(result=str)
    def listarClientes(self):
        clientes = self.cliente_controller.listar()
        return json.dumps(
            [
                {
                    "id": c.id,
                    "tipo": c.tipo.value,
                    "nombre": c.nombre,
                    "tipo_documento": c.tipo_documento.value,
                    "identificacion": c.identificacion,
                    "telefono": c.telefono,
                    "telefono_alterno": c.telefono_alterno,
                    "representante": c.representante,
                    "correo": c.correo,
                    "departamento": c.departamento,
                    "municipio": c.municipio,
                    "centro_poblado": c.centro_poblado,
                    "corregimiento": c.corregimiento,
                    "barrio": c.barrio,
                    "direccion": c.direccion,
                    "referencia": c.referencia,
                    "zona": c.zona.nombre,
                }
                for c in clientes
            ]
        )

    @Slot(str)
    def crearCliente(self, datos_json):
        self.cliente_controller.crear(json.loads(datos_json))

    @Slot(int, str)
    def editarCliente(self, cliente_id, datos_json):
        self.cliente_controller.editar(cliente_id, json.loads(datos_json))

    @Slot(int)
    def eliminarCliente(self, cliente_id):
        self.cliente_controller.eliminar(cliente_id)

    @Slot(result=str)
    def listarUbicaciones(self):
        ubicaciones = self.ubicacion_controller.listar()
        return json.dumps(
            [
                {
                    "id": u.id,
                    "departamento": u.departamento,
                    "municipio": u.municipio,
                    "centro_poblado": u.centro_poblado,
                    "corregimiento": u.corregimiento,
                    "barrio": u.barrio,
                }
                for u in ubicaciones
            ]
        )

    @Slot(str)
    def crearUbicacion(self, datos_json):
        self.ubicacion_controller.crear(json.loads(datos_json))

    @Slot(int, str)
    def editarUbicacion(self, ubicacion_id, datos_json):
        self.ubicacion_controller.editar(ubicacion_id, json.loads(datos_json))

    @Slot(int)
    def eliminarUbicacion(self, ubicacion_id):
        self.ubicacion_controller.eliminar(ubicacion_id)

    @Slot(result=str)
    def listarEmpleados(self):
        empleados = self.empleado_controller.listar()
        return json.dumps(
            [
                {
                    "id": e.id,
                    "nombre": e.nombre,
                    "identificacion": e.identificacion,
                    "telefono": e.telefono,
                    "correo": e.correo,
                    "tipo_sangre": e.tipo_sangre,
                    "activo": e.activo,
                    "departamento": e.departamento,
                    "municipio": e.municipio,
                    "centro_poblado": e.centro_poblado,
                    "corregimiento": e.corregimiento,
                    "barrio": e.barrio,
                    "direccion": e.direccion,
                    "referencia": e.referencia,
                    "zona": e.zona.nombre,
                }
                for e in empleados
            ]
        )

    @Slot(str)
    def crearEmpleado(self, datos_json):
        self.empleado_controller.crear(json.loads(datos_json))

    @Slot(int, str)
    def editarEmpleado(self, empleado_id, datos_json):
        self.empleado_controller.editar(empleado_id, json.loads(datos_json))

    @Slot(int)
    def eliminarEmpleado(self, empleado_id):
        self.empleado_controller.eliminar(empleado_id)
