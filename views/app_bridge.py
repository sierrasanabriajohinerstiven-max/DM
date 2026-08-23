import json
import logging
from datetime import datetime

from PySide6.QtCore import QObject, QMarginsF, Signal, Slot
from PySide6.QtGui import QPageLayout, QPageSize
from PySide6.QtPrintSupport import QPrinter, QPrintDialog
from PySide6.QtWidgets import QFileDialog, QMessageBox

from controllers.dashboard_controller import DashboardController
from controllers.producto_controller import ProductoController
from controllers.categoria_controller import CategoriaController
from controllers.cliente_controller import ClienteController
from controllers.ubicacion_controller import UbicacionController
from controllers.empleado_controller import EmpleadoController
from controllers.asignacion_controller import AsignacionController, obtener_fecha_limite_mes_actual
from controllers.venta_controller import VentaController
from controllers.deuda_controller import DeudaController
from controllers.cartera_controller import CarteraController
from controllers.configuracion_controller import ConfiguracionController
from controllers.mercancia_controller import MercanciaController
from controllers.recibo_controller import ReciboController
from controllers.historial_controller import HistorialController
from controllers.cierre_controller import CierreController
from controllers.calendario_controller import CalendarioController
from controllers.backup_controller import BackupController
from controllers.inventario_controller import InventarioController
from controllers.auth_controller import AuthController
from utils.registro import RUTA_REGISTRO

log = logging.getLogger("stith.impresion")


class AppBridge(QObject):
    """Puente entre el shell de la aplicación (HTML/JS) y los controllers de Python."""

    cerrarSesion = Signal()

    def __init__(self, usuario):
        super().__init__()
        self.usuario = usuario
        self.view = None  # se asigna desde MainWindow una vez creada la vista
        self._printer = None  # el trabajo de impresion en curso, si lo hay
        self.dashboard_controller = DashboardController()
        self.producto_controller = ProductoController()
        self.categoria_controller = CategoriaController()
        self.cliente_controller = ClienteController()
        self.ubicacion_controller = UbicacionController()
        self.empleado_controller = EmpleadoController()
        self.asignacion_controller = AsignacionController()
        self.venta_controller = VentaController()
        self.deuda_controller = DeudaController()
        self.cartera_controller = CarteraController()
        self.configuracion_controller = ConfiguracionController()
        self.mercancia_controller = MercanciaController()
        self.recibo_controller = ReciboController()
        self.historial_controller = HistorialController()
        self.cierre_controller = CierreController()
        self.calendario_controller = CalendarioController()
        self.backup_controller = BackupController()
        self.inventario_controller = InventarioController()
        self.auth_controller = AuthController()

    def set_view(self, view):
        self.view = view
        view.printFinished.connect(self._olvidar_printer)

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
    def listarUsuarios(self):
        return json.dumps(self.auth_controller.listar())

    @Slot(str, str, result=str)
    def crearUsuario(self, identificacion, password):
        return json.dumps(self.auth_controller.crear(identificacion, password))

    @Slot(int, result=str)
    def eliminarUsuario(self, usuario_id):
        return json.dumps(self.auth_controller.eliminar(usuario_id, self.usuario.identificacion))

    @Slot(result=str)
    def obtenerResumenDashboard(self):
        return json.dumps(self.dashboard_controller.resumen())

    @Slot(result=str)
    def obtenerProductosBajoStock(self):
        return json.dumps(self.dashboard_controller.productos_bajo_stock())

    @Slot(result=str)
    def obtenerEmpresa(self):
        """Membrete para los documentos que se arman en el navegador. Va aparte
        de los recibos porque pedirlo por ahi asignaria un consecutivo."""
        from config import EMPRESA

        return json.dumps(EMPRESA)

    @Slot(result=str)
    def marcarNotificacionesLeidas(self):
        return json.dumps(self.dashboard_controller.marcar_notificaciones_leidas())

    @Slot(result=str)
    def silenciarNotificaciones(self):
        return json.dumps(self.dashboard_controller.silenciar_notificaciones())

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
    def obtenerVentasUltimosDias(self):
        return json.dumps(self.dashboard_controller.ventas_ultimos_dias())

    @Slot(result=str)
    def obtenerProductosMasVendidos(self):
        return json.dumps(self.dashboard_controller.productos_mas_vendidos())

    @Slot(result=str)
    def listarProductos(self):
        return json.dumps(self.producto_controller.listar_dict())

    @Slot(str, result=str)
    def buscarProductoPorCodigoBarras(self, codigo_barras):
        producto = self.producto_controller.buscar_por_codigo_barras(codigo_barras)
        if producto is None:
            return json.dumps({"encontrado": False})
        return json.dumps({"encontrado": True, "producto": self.producto_controller.a_dict(producto)})

    @Slot(str, result=str)
    def buscarInfoExternaProducto(self, codigo_barras):
        info = self.producto_controller.buscar_info_externa(codigo_barras)
        if info is None:
            return json.dumps({"encontrado": False})
        return json.dumps({"encontrado": True, **info})

    @Slot(str, int, result=str)
    def sugerirDuplicadosProducto(self, nombre, excluir_id):
        return json.dumps(
            self.producto_controller.sugerir_duplicados(nombre, excluir_id if excluir_id > 0 else None)
        )

    @Slot(str, str, float, float, str, float, int, str, str, result=str)
    def crearProducto(
        self,
        codigo,
        nombre,
        precio,
        stock,
        unidad_base,
        stock_minimo,
        categoria_id,
        codigo_barras,
        presentaciones_json,
    ):
        presentaciones = json.loads(presentaciones_json) if presentaciones_json else []
        return json.dumps(
            self.producto_controller.crear(
                codigo,
                nombre,
                precio,
                stock,
                unidad_base,
                stock_minimo,
                categoria_id if categoria_id > 0 else None,
                codigo_barras,
                presentaciones,
            )
        )

    @Slot(int, str, str, float, str, float, int, str, str, result=str)
    def editarProducto(
        self,
        producto_id,
        codigo,
        nombre,
        precio,
        unidad_base,
        stock_minimo,
        categoria_id,
        codigo_barras,
        presentaciones_json,
    ):
        presentaciones = json.loads(presentaciones_json) if presentaciones_json else []
        return json.dumps(
            self.producto_controller.editar(
                producto_id,
                codigo,
                nombre,
                precio,
                unidad_base,
                stock_minimo,
                categoria_id if categoria_id > 0 else None,
                codigo_barras,
                presentaciones,
            )
        )

    @Slot(result=str)
    def listarCategorias(self):
        return json.dumps(self.categoria_controller.listar())

    @Slot(str, result=str)
    def crearCategoria(self, nombre):
        return json.dumps(self.categoria_controller.crear(nombre))

    @Slot(int, result=str)
    def eliminarCategoria(self, categoria_id):
        return json.dumps(self.categoria_controller.eliminar(categoria_id))

    @Slot(int, int, str, result=str)
    def registrarProduccion(self, producto_id, cantidad, motivo):
        return json.dumps(self.inventario_controller.registrar_produccion(producto_id, cantidad, motivo))

    @Slot(int, int, str, result=str)
    def registrarAjusteInventario(self, producto_id, stock_real, motivo):
        return json.dumps(self.inventario_controller.registrar_ajuste(producto_id, stock_real, motivo))

    @Slot(int, result=str)
    def listarMovimientosInventario(self, producto_id):
        return json.dumps(self.inventario_controller.listar_movimientos(producto_id or None))

    @Slot(int, result=str)
    def eliminarProducto(self, producto_id):
        return json.dumps(self.producto_controller.eliminar(producto_id))

    @Slot(result=str)
    def listarClientes(self):
        clientes = self.cliente_controller.listar()
        # Quien esta bloqueado por mora se calcula de las deudas, no se guarda:
        # ver utils/bloqueo_clientes.py.
        from controllers.configuracion_controller import dias_plazo_fiado
        from database.db import SessionLocal
        from utils.bloqueo_clientes import clientes_bloqueados

        with SessionLocal() as session:
            bloqueados = clientes_bloqueados(session, dias_plazo_fiado(session))

        return json.dumps(
            [
                {
                    "bloqueado": c.id in bloqueados,
                    "id": c.id,
                    "tipo": c.tipo.value,
                    "nombre": c.nombre,
                    "tipo_documento": c.tipo_documento.value,
                    "identificacion": c.identificacion,
                    "telefono": c.telefono,
                    "telefono_alterno": c.telefono_alterno,
                    "es_reparto": c.es_reparto,
                    "representante": c.representante,
                    "correo": c.correo,
                    "departamento": c.departamento,
                    "municipio": c.municipio,
                    "centro_poblado": c.centro_poblado,
                    "corregimiento": c.corregimiento,
                    "barrio": c.barrio,
                    "direccion": c.direccion,
                    "referencia": c.referencia,
                    "zona": c.zona.nombre if c.zona else "",
                }
                for c in clientes
            ]
        )

    @Slot(str, result=str)
    def crearCliente(self, datos_json):
        return json.dumps(self.cliente_controller.crear(json.loads(datos_json)))

    @Slot(int, str, result=str)
    def editarCliente(self, cliente_id, datos_json):
        return json.dumps(self.cliente_controller.editar(cliente_id, json.loads(datos_json)))

    @Slot(int, result=str)
    def eliminarCliente(self, cliente_id):
        return json.dumps(self.cliente_controller.eliminar(cliente_id))

    @Slot(int, result=str)
    def obtenerHistorialCliente(self, cliente_id):
        return json.dumps(self.venta_controller.historial_cliente(cliente_id))

    @Slot(result=str)
    def listarUbicaciones(self):
        ubicaciones = self.ubicacion_controller.listar()
        return json.dumps(
            [
                {
                    "id": u.id,
                    "zona_id": u.zona_id,
                    "departamento": u.departamento,
                    "municipio": u.municipio,
                    "centro_poblado": u.centro_poblado,
                    "corregimiento": u.corregimiento,
                    "barrio": u.barrio,
                }
                for u in ubicaciones
            ]
        )

    # ---------- Zonas: el territorio repartido, con lo que cubre cada una ----------

    @Slot(result=str)
    def obtenerCabeceraListadoClientes(self):
        return json.dumps(self.cliente_controller.datos_listado())

    @Slot(result=str)
    def obtenerCabeceraListadoInventario(self):
        return json.dumps(self.producto_controller.datos_listado())

    @Slot(result=str)
    def listarUbicacionesConZona(self):
        return json.dumps(self.ubicacion_controller.listar_con_zona())

    @Slot(result=str)
    def listarZonasSimples(self):
        return json.dumps(self.ubicacion_controller.zonas_simples())

    @Slot(result=str)
    def listarZonasConUbicaciones(self):
        return json.dumps(self.ubicacion_controller.listar_zonas())

    @Slot(str, str, result=str)
    def crearZona(self, nombre, ubicacion_json):
        ubicacion = json.loads(ubicacion_json) if ubicacion_json else None
        return json.dumps(self.ubicacion_controller.crear_zona(nombre, ubicacion))

    @Slot(int, str, result=str)
    def renombrarZona(self, zona_id, nombre):
        return json.dumps(self.ubicacion_controller.renombrar_zona(zona_id, nombre))

    @Slot(int, result=str)
    def eliminarZona(self, zona_id):
        return json.dumps(self.ubicacion_controller.eliminar_zona(zona_id))

    # zona_id en 0 significa sacarla de su zona: QWebChannel no transporta None.
    @Slot(int, int, result=str)
    def asignarZonaUbicacion(self, ubicacion_id, zona_id):
        return json.dumps(self.ubicacion_controller.asignar_zona(ubicacion_id, zona_id or None))

    @Slot(str, result=str)
    def crearUbicacion(self, datos_json):
        return json.dumps(self.ubicacion_controller.crear(json.loads(datos_json)))

    @Slot(int, str, result=str)
    def editarUbicacion(self, ubicacion_id, datos_json):
        return json.dumps(self.ubicacion_controller.editar(ubicacion_id, json.loads(datos_json)))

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

    @Slot(str, result=str)
    def crearEmpleado(self, datos_json):
        return json.dumps(self.empleado_controller.crear(json.loads(datos_json)))

    @Slot(int, str, result=str)
    def editarEmpleado(self, empleado_id, datos_json):
        return json.dumps(
            self.empleado_controller.editar(empleado_id, json.loads(datos_json))
        )

    @Slot(int, result=str)
    def eliminarEmpleado(self, empleado_id):
        return json.dumps(self.empleado_controller.eliminar(empleado_id))

    @Slot(result=str)
    def obtenerResumenAsignaciones(self):
        return json.dumps(self.asignacion_controller.resumen_por_empleado())

    @Slot(int, result=str)
    def obtenerAsignacion(self, empleado_id):
        return json.dumps(self.asignacion_controller.obtener_asignacion(empleado_id))

    @Slot(int, str, result=str)
    def guardarListaAsignacion(self, empleado_id, items_json):
        return json.dumps(
            self.asignacion_controller.guardar_lista(empleado_id, json.loads(items_json))
        )

    @Slot(result=str)
    def obtenerFechaLimiteMesActual(self):
        return obtener_fecha_limite_mes_actual()

    @Slot(int, result=str)
    def eliminarDetalleAsignacion(self, detalle_id):
        return json.dumps(self.asignacion_controller.eliminar_detalle(detalle_id))

    @Slot(int, result=str)
    def obtenerCuentaDinero(self, empleado_id):
        return json.dumps(self.cartera_controller.cuenta_dinero(empleado_id))

    # empleado_id en 0 es la cartera de la empresa: fiados de ventas directas, que
    # no tienen vendedor que responda por ellos.
    @Slot(int, result=str)
    def obtenerListadoDeudores(self, empleado_id):
        return json.dumps(self.deuda_controller.datos_listado_deudores(empleado_id or None))

    @Slot(result=str)
    def obtenerConfiguracion(self):
        return json.dumps(self.configuracion_controller.obtener())

    @Slot(int, result=str)
    def guardarDiasPlazoFiado(self, dias):
        return json.dumps(self.configuracion_controller.guardar_dias_plazo_fiado(dias))

    @Slot(bool, result=str)
    def guardarPermitirVariosCiclosMes(self, activo):
        return json.dumps(
            self.configuracion_controller.guardar_permitir_varios_ciclos_mes(activo)
        )

    @Slot(int, result=str)
    def guardarDiasAnticipoCiclo(self, dias):
        return json.dumps(self.configuracion_controller.guardar_dias_anticipo_ciclo(dias))

    @Slot(result=str)
    def listarMercancias(self):
        return json.dumps(self.mercancia_controller.listar())

    @Slot(int, result=str)
    def obtenerDetalleMercancia(self, asignacion_id):
        return json.dumps(self.mercancia_controller.detalle(asignacion_id))

    @Slot(int, int, str, result=str)
    def registrarDevolucionMercancia(self, detalle_id, cantidad, motivo):
        return json.dumps(
            self.asignacion_controller.registrar_devolucion(detalle_id, cantidad, motivo)
        )

    @Slot(int, result=str)
    def obtenerSobrantesPendientes(self, empleado_id):
        return json.dumps(self.asignacion_controller.obtener_sobrantes_pendientes(empleado_id))

    @Slot(int, str, result=str)
    def resolverSobrantes(self, empleado_id, accion):
        return json.dumps(self.asignacion_controller.resolver_sobrantes(empleado_id, accion))

    @Slot(int, float, str, result=str)
    def registrarEntregaDinero(self, empleado_id, monto, observaciones):
        return json.dumps(
            self.asignacion_controller.registrar_entrega(empleado_id, monto, observaciones)
        )

    @Slot(int, str, result=str)
    def obtenerListaAsignacionHastaFecha(self, empleado_id, fecha_iso):
        return json.dumps(self.asignacion_controller.obtener_lista_hasta_fecha(empleado_id, fecha_iso))

    @Slot(int, str, result=str)
    def obtenerIngresoDia(self, empleado_id, fecha_iso):
        return json.dumps(self.asignacion_controller.ingreso_dia(empleado_id, fecha_iso))

    @Slot(int, str, result=str)
    def exportarAsignacionExcel(self, empleado_id, nombre_sugerido):
        if self.view is None:
            return json.dumps({"ok": False, "error": "La ventana no está lista."})
        ruta, _ = QFileDialog.getSaveFileName(
            self.view, "Exportar a Excel", nombre_sugerido, "Libro de Excel (*.xlsx)"
        )
        if not ruta:
            return json.dumps({"ok": False, "error": "cancelado"})
        if not ruta.lower().endswith(".xlsx"):
            ruta += ".xlsx"
        return json.dumps(self.asignacion_controller.exportar_excel(empleado_id, ruta))

    def _describir_impresora(self, printer) -> str:
        """Lo que hace falta saber de un trabajo que no salio: quien iba a
        imprimirlo, en que hoja y con que margenes acabo de verdad."""
        try:
            disposicion = printer.pageLayout()
            m = disposicion.margins(QPageLayout.Unit.Millimeter)
            return (
                f"impresora={printer.printerName()!r} "
                f"valida={printer.isValid()} "
                f"salida={printer.outputFormat().name} "
                f"archivo={printer.outputFileName()!r} "
                f"hoja={disposicion.pageSize().name()!r} "
                f"margenes_mm=({m.left():.1f},{m.top():.1f},{m.right():.1f},{m.bottom():.1f}) "
                f"hoja_completa={printer.fullPage()} "
                f"resolucion={printer.resolution()} "
                f"copias={printer.copyCount()}"
            )
        except Exception as e:  # noqa: BLE001
            return f"<no se pudo describir la impresora: {e}>"

    def _margenes_al_borde(self, printer) -> None:
        """Deja la factura duena de toda la hoja.

        La plantilla dibuja la carta al milimetro, asi que pide margen cero. Casi
        ninguna impresora de tinta acepta eso en papel normal: tienen un borde que
        no alcanzan, y ahi setPageMargins devuelve False y deja los margenes de
        Qt. La factura sale corrida o no sale, y nadie se entera porque el valor
        de retorno se ignoraba. Si los rechaza, se pasa a hoja completa, que es
        justo el modo para cuando el que pinta la pagina entera es uno mismo.
        """
        if printer.setPageMargins(QMarginsF(0, 0, 0, 0), QPageLayout.Unit.Millimeter):
            return
        log.warning(
            "La impresora rechazo los margenes de cero; se pasa a hoja completa. %s",
            self._describir_impresora(printer),
        )
        printer.setFullPage(True)

    def _enviar_a_impresora(self, printer) -> None:
        """Manda la vista a imprimir y sostiene el QPrinter hasta que termine.

        Imprimir es asincrono: si el QPrinter fuera una variable local, Python lo
        destruiria al volver de aqui y el trabajo moriria a medias, sin aviso.
        """
        log.info("Enviando a imprimir. %s", self._describir_impresora(printer))
        self._printer = printer
        try:
            self.view.print(printer)
        except Exception:
            self._printer = None
            log.exception("Fallo al enviar el trabajo a la impresora")
            self._avisar_fallo_impresion(
                "No se pudo enviar el documento a la impresora."
            )

    def _olvidar_printer(self, ok: bool) -> None:
        printer = self._printer
        if ok:
            log.info("Impresion terminada correctamente.")
        else:
            # Qt no dice por que: lo unico que queda es dejar constancia de con
            # que se intento, que es lo que luego permite reconstruir el fallo.
            detalle = self._describir_impresora(printer) if printer else "<sin impresora>"
            log.error("La impresion termino con error. %s", detalle)
            self._avisar_fallo_impresion(
                "La impresora no completo el trabajo.\n\n"
                "Revise que este encendida, con papel y sin trabajos atascados "
                "en la cola de impresion de Windows."
            )
        self._printer = None

    def _avisar_fallo_impresion(self, mensaje: str) -> None:
        """Un fallo de impresion tiene que verse. Antes no se veia nada."""
        QMessageBox.warning(
            self.view,
            "No se pudo imprimir",
            f"{mensaje}\n\nDetalles tecnicos en:\n{RUTA_REGISTRO}",
        )

    @Slot()
    def imprimirVista(self):
        if self.view is None:
            log.error("Se pidio imprimir sin vista asignada.")
            return
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        dialogo = QPrintDialog(printer, self.view)
        if dialogo.exec() == QPrintDialog.DialogCode.Accepted:
            self._enviar_a_impresora(printer)
        else:
            log.info("El usuario cancelo el dialogo de impresion.")

    @Slot(str)
    def exportarVistaPdf(self, nombre_sugerido):
        if self.view is None:
            return
        ruta, _ = QFileDialog.getSaveFileName(
            self.view, "Exportar a PDF", nombre_sugerido, "Documento PDF (*.pdf)"
        )
        if not ruta:
            return
        if not ruta.lower().endswith(".pdf"):
            ruta += ".pdf"
        self.view.page().printToPdf(ruta)

    def _hoja_carta(self) -> QPageLayout:
        """La factura dibuja la hoja carta al milimetro, asi que Qt no puede
        imponer ni su A4 por defecto ni margenes propios."""
        return QPageLayout(
            QPageSize(QPageSize.PageSizeId.Letter),
            QPageLayout.Orientation.Portrait,
            QMarginsF(0, 0, 0, 0),
        )

    @Slot()
    def imprimirFactura(self):
        if self.view is None:
            log.error("Se pidio imprimir una factura sin vista asignada.")
            return
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        printer.setPageSize(QPageSize(QPageSize.PageSizeId.Letter))
        dialogo = QPrintDialog(printer, self.view)
        if dialogo.exec() == QPrintDialog.DialogCode.Accepted:
            # Despues del dialogo y no antes: al elegir impresora, Qt rehace la
            # disposicion de pagina con la del equipo elegido y se lleva por
            # delante cualquier margen puesto de antemano.
            self._margenes_al_borde(printer)
            self._enviar_a_impresora(printer)
        else:
            log.info("El usuario cancelo el dialogo de impresion de la factura.")

    @Slot(str)
    def exportarFacturaPdf(self, nombre_sugerido):
        if self.view is None:
            return
        ruta, _ = QFileDialog.getSaveFileName(
            self.view, "Exportar factura", nombre_sugerido, "Documento PDF (*.pdf)"
        )
        if not ruta:
            return
        if not ruta.lower().endswith(".pdf"):
            ruta += ".pdf"
        self.view.page().printToPdf(ruta, self._hoja_carta())

    @Slot(result=str)
    def obtenerMercanciasActivas(self):
        return json.dumps(self.asignacion_controller.mercancias_activas())

    @Slot(int, result=str)
    def obtenerAsignacionesDelVendedor(self, empleado_id):
        return json.dumps(self.venta_controller.asignaciones_del_vendedor(empleado_id))

    # asignacion_id en 0 significa "la mercancia del mes en curso": QWebChannel no
    # transporta None por un parametro declarado int.
    @Slot(int, int, result=str)
    def obtenerProductosDisponiblesVenta(self, empleado_id, asignacion_id=0):
        return json.dumps(
            self.venta_controller.productos_disponibles(empleado_id, asignacion_id or None)
        )

    @Slot(int, int, float, float, str, int, str, result=str)
    def crearVenta(
        self, empleado_id, cliente_id, monto_efectivo, monto_electronico,
        items_json, asignacion_id=0, fecha_iso="",
    ):
        return json.dumps(
            self.venta_controller.crear(
                empleado_id, cliente_id, monto_efectivo, monto_electronico,
                json.loads(items_json), asignacion_id or None, fecha_iso or None,
            )
        )

    @Slot(int, result=str)
    def obtenerDatosFactura(self, venta_id):
        return json.dumps(self.venta_controller.datos_factura(venta_id))

    @Slot(int, result=str)
    def obtenerResumenCierre(self, empleado_id):
        return json.dumps(self.cierre_controller.obtener_resumen(empleado_id))

    @Slot(int, str, result=str)
    def guardarCierre(self, empleado_id, datos_json):
        return json.dumps(self.cierre_controller.guardar_cierre(empleado_id, json.loads(datos_json)))

    @Slot(int, int, result=str)
    def obtenerResumenCalendario(self, anio, mes):
        return json.dumps(self.calendario_controller.resumen_mes(anio, mes))

    @Slot(str, result=str)
    def obtenerDetalleDia(self, fecha_iso):
        return json.dumps(self.calendario_controller.detalle_dia(fecha_iso))

    @Slot(int, int, int, result=str)
    def obtenerResumenCalendarioVendedor(self, empleado_id, anio, mes):
        return json.dumps(self.calendario_controller.resumen_mes(anio, mes, empleado_id))

    @Slot(int, str, result=str)
    def obtenerDetalleDiaVendedor(self, empleado_id, fecha_iso):
        return json.dumps(self.calendario_controller.detalle_dia(fecha_iso, empleado_id))

    @Slot(result=str)
    def listarDeudores(self):
        return json.dumps(self.deuda_controller.listar_deudores())

    @Slot(int, result=str)
    def listarDeudasPorCliente(self, cliente_id):
        return json.dumps(self.deuda_controller.listar_deudas_por_cliente(cliente_id))

    @Slot(int, str, float, str, result=str)
    def registrarAbonoCliente(self, cliente_id, grupo_id, monto, observaciones):
        return json.dumps(
            self.deuda_controller.registrar_abono(cliente_id, grupo_id, monto, observaciones)
        )

    @Slot(result=str)
    def obtenerCarteraVendedores(self):
        return json.dumps(self.cartera_controller.resumen_vendedores())

    @Slot(int, result=str)
    def obtenerResumenVendedor(self, empleado_id):
        return json.dumps(self.dashboard_controller.resumen_vendedor(empleado_id))

    @Slot(int, result=str)
    def obtenerEstadoCuentaVendedor(self, empleado_id):
        return json.dumps(self.cartera_controller.estado_cuenta(empleado_id))

    @Slot(int, int, float, str, result=str)
    def registrarAbonoCartera(self, empleado_id, entrega_id, monto, observaciones):
        return json.dumps(
            self.cartera_controller.registrar_abono(empleado_id, entrega_id, monto, observaciones)
        )

    @Slot(str, result=str)
    def listarRegistroVentas(self, filtros_json):
        filtros = json.loads(filtros_json) if filtros_json else {}
        return json.dumps(self.recibo_controller.listar(filtros))

    @Slot(result=str)
    def obtenerCabeceraListadoVentas(self):
        return json.dumps(self.recibo_controller.datos_listado())

    @Slot(int, float, float, str, str, result=str)
    def crearVentaDirecta(self, cliente_id, monto_efectivo, monto_electronico, items_json, fecha_iso):
        return json.dumps(
            self.venta_controller.crear_venta_directa(
                cliente_id, monto_efectivo, monto_electronico,
                json.loads(items_json), fecha_iso or None,
            )
        )

    @Slot(result=str)
    def productosConStock(self):
        """Inventario disponible para una venta directa de la empresa."""
        return json.dumps(
            [
                {
                    "producto_id": p.id,
                    "codigo": p.codigo,
                    "nombre": p.nombre,
                    "descripcion": p.descripcion,
                    "categoria": p.categoria.nombre if p.categoria else "",
                    "precio": p.precio,
                    "disponible": p.stock,
                    "unidad_base": p.unidad_base,
                    "unidad_texto": p.unidad_texto,
                    "presentaciones": [
                        {
                            "id": pr.id,
                            "nombre": pr.nombre,
                            "factor": pr.factor,
                            "precio": pr.precio,
                            "es_predeterminada": pr.es_predeterminada,
                        }
                        for pr in p.presentaciones
                    ],
                }
                for p in self.producto_controller.listar()
                if p.stock > 0
            ]
        )

    @Slot(int, result=str)
    def obtenerDatosEntrega(self, asignacion_id):
        return json.dumps(self.recibo_controller.datos_entrega(asignacion_id))

    @Slot(int, result=str)
    def obtenerDatosEntregaLote(self, entrega_id):
        return json.dumps(self.recibo_controller.datos_entrega_lote(entrega_id))

    @Slot(int, result=str)
    def obtenerDatosAbonoCliente(self, abono_id):
        return json.dumps(self.recibo_controller.datos_abono_cliente(abono_id))

    @Slot(int, result=str)
    def obtenerDatosAbonoVendedor(self, abono_id):
        return json.dumps(self.recibo_controller.datos_abono_vendedor(abono_id))

    @Slot(int, result=str)
    def obtenerDatosRecibo(self, numero):
        return json.dumps(self.recibo_controller.datos_impresion(numero))

    @Slot(result=str)
    def listarHistorial(self):
        return json.dumps(self.historial_controller.listar())

    # ---------- Copias de seguridad ----------

    @Slot(result=str)
    def obtenerResumenBackups(self):
        return json.dumps(self.backup_controller.resumen())

    @Slot(result=str)
    def crearBackup(self):
        return json.dumps(self.backup_controller.crear("manual"))

    @Slot(str, result=str)
    def restaurarBackup(self, nombre):
        return json.dumps(self.backup_controller.restaurar(nombre))

    @Slot(str, result=str)
    def eliminarBackup(self, nombre):
        return json.dumps(self.backup_controller.eliminar(nombre))

    @Slot(result=str)
    def abrirCarpetaBackups(self):
        return json.dumps(self.backup_controller.abrir_carpeta())

    @Slot(str, result=str)
    def exportarBackup(self, nombre):
        if self.view is None:
            return json.dumps({"ok": False, "error": "La ventana no está lista."})
        ruta, _ = QFileDialog.getSaveFileName(
            self.view, "Guardar copia de seguridad en...", nombre, "Base de datos (*.db)"
        )
        if not ruta:
            return json.dumps({"ok": False, "error": "cancelado"})
        if not ruta.lower().endswith(".db"):
            ruta += ".db"
        return json.dumps(self.backup_controller.exportar(nombre, ruta))

    @Slot(result=str)
    def borrarBaseDeDatos(self):
        """Vacia la base, pero solo despues de guardar una copia donde el usuario
        elija. Si cancela el dialogo no se borra nada: elegir destino es parte
        de la operacion, no un paso opcional previo."""
        if self.view is None:
            return json.dumps({"ok": False, "error": "La ventana no está lista."})
        sugerido = f"stith_antes_de_borrar_{datetime.now():%Y-%m-%d_%H%M%S}.db"
        ruta, _ = QFileDialog.getSaveFileName(
            self.view,
            "Guardar la copia obligatoria antes de borrar...",
            sugerido,
            "Base de datos (*.db)",
        )
        if not ruta:
            return json.dumps({"ok": False, "error": "cancelado"})
        if not ruta.lower().endswith(".db"):
            ruta += ".db"
        return json.dumps(self.backup_controller.borrar_todo(ruta))

    @Slot(result=str)
    def importarBackup(self):
        if self.view is None:
            return json.dumps({"ok": False, "error": "La ventana no está lista."})
        ruta, _ = QFileDialog.getOpenFileName(
            self.view, "Elegir copia de seguridad", "", "Base de datos (*.db)"
        )
        if not ruta:
            return json.dumps({"ok": False, "error": "cancelado"})
        return json.dumps(self.backup_controller.importar(ruta))
