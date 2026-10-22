"""Vista previa de las impresiones con datos de EJEMPLO.

Sirve para ver cómo sale cada documento (factura, recibo de abono y los listados) aunque la
tienda todavía no tenga ventas, clientes ni pedidos. Nada se guarda en la base ni consume un
número de factura o de recibo: todo se arma en memoria y los números salen como 0000.
"""

from __future__ import annotations

from datetime import date, datetime

from config import EMPRESA
from controllers.recibo_controller import ReciboController
from interfaz.impresion import Reporte, VistaPreviaPdf, ver_reporte
from utils import temporales
from utils.numero_a_letras import pesos_en_letras

# (clave, texto del boton, que muestra)
DOCUMENTOS = [
    ("factura", "Factura de venta", "La factura con 3 productos."),
    ("abono", "Recibo de abono", "El recibo que se entrega cuando un cliente paga una deuda."),
    ("clientes", "Lista de clientes", "El listado que sale de Clientes."),
    ("inventario", "Productos por acabarse", "El listado para pedir al proveedor."),
    ("recibos", "Listado de facturas y recibos", "El listado que sale de Facturas, con totales."),
    ("pedidos", "Lista de pedidos", "El listado que sale de Pedidos."),
]

CLIENTE_EJEMPLO = {
    "nombre": "Cliente de ejemplo",
    "documento": "900.123.456-7",
    "telefono": "300 123 4567",
    "ciudad": "Municipio",
    "barrio": "Barrio Centro",
    "direccion": "Calle 10 # 5-20",
}


def datos_factura_ejemplo() -> dict:
    items = [
        {"codigo": "ARR", "nombre": "Arroz 500 g", "descripcion": "Caja x 24", "cantidad": 2,
         "precio_unitario": 54000.0},
        {"codigo": "ACE", "nombre": "Aceite de cocina 1 L", "descripcion": "", "cantidad": 6,
         "precio_unitario": 11500.0},
        {"codigo": "GAS", "nombre": "Gaseosa 1,5 L", "descripcion": "Canastilla x 12", "cantidad": 1,
         "precio_unitario": 38400.0},
    ]
    for i in items:
        i["total"] = i["cantidad"] * i["precio_unitario"]
    total = sum(i["total"] for i in items)
    hoy = date.today()
    return {
        "ok": True,
        "empresa": EMPRESA,
        "consecutivo": "0000",
        "fecha": {"dia": f"{hoy.day:02d}", "mes": f"{hoy.month:02d}", "anio": str(hoy.year)},
        "cliente": dict(CLIENTE_EJEMPLO),
        "titulo_numero": "FACTURA DE VENTA No.",
        "rotulo_firma": "FIRMA DEL CLIENTE",
        "vendedor": EMPRESA["nombre"],
        "forma_pago": "Crédito",
        "items": items,
        "total": total,
        "total_letras": pesos_en_letras(total),
    }


def datos_recibo_ejemplo() -> dict:
    ahora = datetime.now()
    return ReciboController()._documento_abono(
        consecutivo=0, fecha=ahora, quien=dict(CLIENTE_EJEMPLO),
        concepto="Abono a cuenta de factura No. 0000", monto=100000.0, factura_numero="0000",
        factura_fecha=ahora, pendiente=82600.0, recibio=EMPRESA["nombre"])


def reporte_ejemplo(clave: str) -> Reporte:
    if clave == "clientes":
        filas = [["Ana Pérez", "300 123 4567", "Centro", "Cliente", ""],
                 ["Tienda La Esquina", "311 765 4321", "Norte", "Tienda", ""],
                 ["Carlos Gómez", "320 555 0101", "Sur", "Cliente", "Bloqueado por mora"]]
        return Reporte("Clientes", ["Nombre", "Teléfono", "Zona", "Tipo", "Estado"], filas,
                       etiqueta_tipo="CLIENTES", resumen=f"{len(filas)} cliente(s). (Ejemplo)")
    if clave == "inventario":
        filas = [["ACE", "Aceite de cocina 1 L", "3", "10"], ["ARR", "Arroz 500 g", "8", "20"],
                 ["SAL", "Sal refinada 1 kg", "2", "12"]]
        return Reporte("Productos por acabarse", ["Código", "Producto", "Quedan", "Mínimo"], filas,
                       etiqueta_tipo="BAJO STOCK",
                       resumen=f"{len(filas)} producto(s) por debajo del mínimo. (Ejemplo)",
                       columnas_numero={2, 3})
    if clave == "recibos":
        filas = [["0003", "21/10/2026", "Venta", "Ana Pérez", "$ 105.000", "$ 12.000"],
                 ["0002", "20/10/2026", "Abono", "Tienda La Esquina", "$ 50.000", ""],
                 ["0001", "19/10/2026", "Venta", "Carlos Gómez", "$ 230.000", "$ 230.000"]]
        return Reporte("Recibos", ["Número", "Fecha", "Tipo", "Cliente", "Total", "Pendiente"], filas,
                       etiqueta_tipo="RECIBOS", resumen="Ejemplo  ·  3 recibos.", columnas_numero={4, 5},
                       caja_totales=[("Total facturado", "$ 335.000"), ("Sin cobrar", "$ 242.000")])
    if clave == "pedidos":
        filas = [["Ana Pérez", "Negocio", "2 cajas de arroz · 1 aceite", "Viernes", "Pendiente"],
                 ["Tienda La Esquina", "Tienda", "5 canastillas de gaseosa", "Sábado", "Listo"]]
        return Reporte("Pedidos", ["Para quién", "Tipo", "Qué lleva", "Para cuándo", "Estado"], filas,
                       etiqueta_tipo="PEDIDOS", resumen=f"{len(filas)} pedido(s). (Ejemplo)")
    raise KeyError(clave)


def mostrar(clave: str, parent, motor_getter) -> None:
    """Abre la vista previa del documento de ejemplo `clave`. `motor_getter()` da el motor de
    facturas (solo se pide para la factura y el recibo)."""
    if clave in ("factura", "abono"):
        datos = datos_factura_ejemplo() if clave == "factura" else datos_recibo_ejemplo()
        motor = motor_getter()
        ruta = temporales.ruta_pdf(f"DM_Ejemplo_{clave}")

        def abrir(pdf: str) -> None:
            VistaPreviaPdf(pdf, "Vista previa (ejemplo)",
                           al_imprimir=lambda: motor.imprimir(datos, ventana_padre=parent),
                           parent=parent).exec()

        def fallo(mensaje: str) -> None:
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.warning(parent, "Vista previa", mensaje)

        motor.exportar_pdf(datos, ruta, al_terminar=abrir, al_fallar=fallo)
        return
    ver_reporte(parent, reporte_ejemplo(clave), "Vista previa (ejemplo)")
