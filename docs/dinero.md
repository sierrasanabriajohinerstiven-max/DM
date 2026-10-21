# Dinero y decimales

DM guarda los importes como `Float` (el `REAL` de SQLite, un decimal binario de 64
bits). La auditoría de la versión 1.2.0 pidió decidir si eso es seguro o hay que pasar
a enteros. **Decisión: no se cambia el esquema; se endurecen los puntos donde sí había
errores y se dejan pruebas que miden la deriva.** Aquí está el razonamiento, con lo que
se midió, y un plan por si algún día hay que migrar.

## Dónde hay dinero

| Columna | Qué guarda |
|---------|------------|
| `productos.precio`, `presentaciones_producto.precio` | Precio de venta |
| `venta_detalle.precio_unitario` | Precio al que se facturó cada línea |
| `ventas.monto_efectivo`, `ventas.monto_electronico` | Lo cobrado al vender |
| `deudas.precio_unitario`, `monto_pagado`, `monto_devuelto` | Lo que se fió, lo abonado y lo cancelado por devoluciones |
| `abonos_cliente.monto` | Cada abono |
| `apuntes_caja.monto` | La libreta de caja |
| `devoluciones.valor`, `aplicado_a_deuda`, `reembolso`; `devolucion_detalle.precio_unitario` | Devoluciones |

Las cantidades (`stock`, `cantidad`, `factor`) también son `Float` a propósito: un
producto que se vende por kilo o litro se mueve en fracciones.

## Qué se midió

1. **Los importes que entran son pesos enteros.** La pantalla solo deja escribir precios
   enteros (`SpinPesos`) y cantidades enteras, así que `cantidad × precio` es exacto en
   binario (un entero por debajo de 2⁵³ ≈ 9 × 10¹⁵ no pierde nada). El techo de validación
   (`LIMITE_DINERO` = 10¹², `utils/numeros.py`) deja un margen enorme.
2. **Lo único que genera decimales** es repartir lo fiado entre las líneas de una venta.
   Ahí sí había un error real, **no de `Float` sino de redondeo**: cada línea se redondeaba
   por separado y la deuda podía quedar 1–3 pesos arriba o abajo (una venta de 24.493
   pagando 3.499 dejaba la deuda en 20.995 en vez de 20.994; se reprodujo en el paso 21 de
   500 operaciones aleatorias). Se corrigió con un reparto de «mayor resto» que suma
   exactamente (`repartir_proporcional`).
3. **Después de la corrección, la deriva medida es 0,0000 pesos** en `tests/dinero.py`: 500
   operaciones aleatorias con semilla fija (ventas con precios incómodos como 333, 777,
   2.999, pagos parciales, abonos y devoluciones) comparando tras cada paso la deuda por
   cinco caminos (cartera, dashboard, listado de facturas, conciliación, líneas de deuda)
   y la ecuación de conservación.
4. **Todas las comparaciones usan una tolerancia explícita** (`0,01` para dinero,
   `0,0001` para cantidades) y los saldos se redondean a 2 decimales
   (`Deuda.monto_pendiente`, `round(x, 2)`), de modo que el ruido de coma flotante no
   cambia ningún resultado visible.

## Por qué no migrar a enteros ahora

- **Riesgo alto, beneficio bajo hoy.** Habría que tocar ~25 columnas, cada cálculo y cada
  pantalla, y convertir los datos históricos de una tienda en producción. El único error de
  dinero encontrado no venía del tipo de dato.
- Los precios y cantidades de hoy son enteros: el `Float` los representa sin error.
- La suite de dinero detectaría de inmediato una regresión (500 pasos, 5 fuentes).

## Cuándo sí habría que migrar

Si se agregan **descuentos en porcentaje, impuestos (IVA), precios con centavos o
cantidades fraccionarias vendidas desde la pantalla**, los productos dejan de ser exactos y
habría que pasar a **enteros en la unidad mínima** (pesos o centavos). Plan, sin ejecutar:

1. Elegir la unidad (pesos enteros bastan mientras no haya centavos).
2. Nueva columna `*_cent INTEGER` por cada importe, llenada con `ROUND(valor * 100)` y
   verificada: `ABS(valor * 100 - valor_cent) < 0.5` para **todas** las filas; si alguna
   falla, se detiene y se revisa a mano (no se convierte a ciegas).
3. Mover el código a leer/escribir las columnas nuevas detrás de funciones `a_pesos()` /
   `de_pesos()` para que las pantallas no cambien.
4. Probar la migración con copias de bases de versiones anteriores (`tests/migraciones.py`
   ya tiene el patrón) y con `tests/dinero.py`, que debe seguir en 0 de deriva.
5. Retirar las columnas viejas en una versión posterior, no en la misma.
