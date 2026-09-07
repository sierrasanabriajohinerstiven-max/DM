"""Impresión y PDF de facturas y recibos de abono.

La plantilla (HTML/CSS/JS de hoja carta) se conserva de la interfaz vieja y se
imprime con un QWebEngineView OCULTO — nunca se muestra, nunca recibe el ratón,
así que el bug de parpadeo del compositor de Chromium no aplica. (Plan §6.)

Los datos vienen de `venta_controller.datos_factura()` /
`recibo_controller.datos_abono_cliente()` / `recibo_controller.datos_impresion()`,
sin cambios.
"""
