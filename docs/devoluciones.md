# Devoluciones y anulaciones de ventas

Antes de la versión 1.3 DM no tenía forma de corregir una factura mal hecha: la única
salida era tocar la base de datos a mano. Esta página describe cómo funciona ahora y
**qué decisiones se tomaron**. DM no traía ninguna política comercial para esto, así
que en cada punto se eligió el criterio más conservador; si el negocio quiere otra
regla, está en un solo lugar (`controllers/devolucion_controller.py`) y cada regla
tiene su prueba en `tests/devoluciones.py`.

## Lo que no cambia

- **La factura emitida no se modifica ni se borra**, y su número no se reutiliza. Se
  puede volver a imprimir tal como salió.
- Una devolución es **un documento aparte**, con su propio número de la misma serie de
  recibos que usan las facturas y los abonos. Nunca se reutiliza un número.

## Las reglas

| # | Regla |
|---|-------|
| 1 | Solo se devuelve lo que se vendió. Por línea: cantidad ≤ vendida − ya devuelta. La misma línea repetida en una petición se suma. |
| 2 | Se valora a **precio de la factura**, no al precio de hoy. |
| 3 | El valor devuelto **baja primero lo que el cliente todavía debe de esa factura**. Lo que sobra es un **reembolso**: dinero que hay que devolverle. |
| 4 | DM **registra** el reembolso pero **no mueve la caja** (la libreta de caja es manual). |
| 5 | La mercancía vuelve al inventario con un movimiento de tipo *Devolución*, salvo que se indique que llegó dañada: en ese caso la devolución se registra pero el stock no sube. |
| 6 | **Anular** es devolver todo lo que quede por devolver. Una venta ya anulada no se puede anular otra vez. |
| 7 | Todo ocurre en **una sola transacción**: si algo falla no queda nada a medias y el número no se gasta. |
| 8 | Queda en el **historial** y en el listado de recibos (tipo *Devolución*). |
| 9 | Una devolución necesita un **motivo** escrito. |

## Ejemplos

Venta de 10 unidades a $1.000; el cliente pagó $4.000 y debe $6.000.

- Devuelve 5 → valor $5.000: **todo baja su deuda** (queda debiendo $1.000), reembolso $0.
- Después devuelve las otras 5 → valor $5.000: **$1.000 saldan la deuda** y **$4.000** (lo que
  ya había pagado) son **reembolso**. La venta queda anulada.

Venta de contado de $10.000, devuelve 3 unidades → valor $3.000, sin deuda que bajar:
**reembolso $3.000**.

## Cómo se ven las cifras

- **Facturado** no cambia: sigue siendo lo que se facturó.
- **Devuelto** (nuevo, `devuelto_mes`): lo devuelto en el mes, contado el día de la
  devolución (no el de la venta original).
- **Recaudado** descuenta los reembolsos. Cobró $4.000 y los devolvió → recaudado $0.
- Se cumple siempre: `facturado − devuelto = cobrado al vender + abonos − reembolsos + pendiente`
  (la prueba D10 lo verifica).
- La deuda cancelada por una devolución **no cuenta como dinero cobrado**: se guarda
  aparte (`deudas.monto_devuelto`) y baja el saldo pendiente.
- Si el cliente estaba bloqueado por una deuda vencida y anula esa factura, se desbloquea
  solo (el bloqueo se calcula a partir de las deudas pendientes).

## Lo que todavía no está

- **La impresión.** La plantilla de factura no tiene un formato de devolución; pedir
  imprimir una devolución responde con un mensaje claro. El movimiento sí queda registrado
  con su número.
- **Corregir una devolución.** Una devolución hecha no se edita ni se deshace. Si se
  registró por error, la forma correcta es una nueva venta (que tendrá su propia factura).
- **Reembolso automático en caja.** Ver `docs/caja.md`.
