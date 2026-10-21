# Caja, dinero recibido y cuadre

## Cuatro cosas distintas

DM maneja cuatro cifras que **no son lo mismo** y que antes se mezclaban en la cabeza de
quien miraba las pantallas:

| Cifra | Qué es | De dónde sale |
|-------|--------|---------------|
| **Facturado** | El valor de lo que se vendió, se cobre o se fíe. | Ventas (`venta_detalle`). No cambia si hay devoluciones. |
| **Recibido** | La plata que de verdad entró: lo cobrado al vender + los abonos − los reembolsos. | `ventas.monto_efectivo/electronico`, `abonos_cliente`, `devoluciones.reembolso`. |
| **Pendiente** | Lo que los clientes todavía deben. | `deudas` (`cantidad × precio − pagado − devuelto`). |
| **Movimientos manuales** | La libreta de caja: lo que el dueño anota a mano. | `apuntes_caja`. |

Se cumple siempre (lo verifican `tests/coherencia.py` y `tests/devoluciones.py`):

```
facturado − devuelto = cobrado al vender + abonos − reembolsos + pendiente
```

## Decisión: la libreta NO se alimenta sola

La libreta de caja (`apuntes_caja`) es del dueño: ganancias que retira, gastos, préstamos.
**No se escribe en ella automáticamente desde las ventas ni los abonos.** Razones:

1. **Duplicaría ingresos**: quien ya anota a mano lo que cobra vería cada venta dos veces,
   y el saldo de la libreta dejaría de ser el que él lleva.
2. **Alteraría el histórico**: el saldo de todos los meses pasados cambiaría de golpe.
3. **No se puede deshacer limpio**: un apunte automático que luego se edita a mano deja
   de coincidir con su origen.

En su lugar existe una **conciliación de solo lectura**
(`CajaController.conciliacion`) que muestra, para un rango de fechas, cada cifra por
separado y de dónde sale, junto al saldo de la libreta. Así se puede comparar sin tocar
nada. Si algún día se quiere integrar de verdad, el camino seguro es que cada apunte
tenga un **origen** (`venta`, `abono`, `devolucion` o `manual`) y que los automáticos no
se puedan editar; eso requiere una migración y una decisión del negocio sobre el saldo
histórico, por eso no se hizo.

## Reembolsos

Una devolución con reembolso (ver `docs/devoluciones.md`) **no** crea un apunte de caja
de salida. Si el dinero se devolvió en efectivo, el dueño lo anota en la libreta como
una salida. La conciliación muestra el reembolso para que se acuerde.

## Editar y borrar apuntes

Editar un apunte modifica ese mismo registro (antes creaba uno nuevo y borraba el viejo,
dejando un apunte suelto si el viejo ya no existía). Los apuntes manuales sí se pueden
editar y borrar; son del dueño.
