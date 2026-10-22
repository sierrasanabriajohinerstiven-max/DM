# Pruebas

```bat
venv\Scripts\python tests\todo.py            :: todas
venv\Scripts\python tests\todo.py --rapido   :: sin las más lentas
```

Cada suite es un archivo en `tests/` que se puede correr sola. Cada **escenario** corre en su
propio proceso con una carpeta de datos temporal (`DM_DATA_DIR`) que se borra al terminar; si
un escenario se cuelga a los 180 s se cuenta como fallo en vez de bloquear todo. Ninguna
prueba toca la base de datos real ni las copias de seguridad reales.

| Suite | Qué verifica |
|-------|--------------|
| `contrato` | Las reglas numéricas del negocio: presentaciones, fiado proporcional, abonos, bloqueo por mora, numeración que no se reutiliza, facturado vs recaudado, y los errores corregidos en la primera ronda. |
| `validacion` | Entradas inválidas y límites: NaN, infinito, negativos, textos, montos absurdos, ids que no existen, abonos repetidos. Un rechazo no deja nada a medias. |
| `transacciones` | Fallos inyectados a mitad de una venta o un abono (excepción, commit que falla como un disco lleno, historial caído): la base queda intacta y el número de factura no se gasta. |
| `migraciones` | Una base de una versión anterior (esquema real de `tests/fixtures`) migra sin perder datos, queda igual a una nueva, es idempotente, sobrevive a una migración interrumpida y la copia del día se toma antes de migrar. |
| `respaldos` | Copias, restauración, importación y exportación ante archivos corruptos, bloqueos, disco lleno, rutas peligrosas y rotación. |
| `inventario` | Editar productos ya vendidos por presentación, autocompletado de Open Food Facts ante 17 tipos de fallo, alertas de stock, borrado y conversiones. |
| `devoluciones` | Las reglas de `docs/devoluciones.md`, de punta a punta, incluido sobre una base migrada. |
| `coherencia` | La misma cifra por todos los caminos (deuda, facturado, recaudado) y el saldo impreso en el recibo de abono. |
| `documentos` | El total en letras en español correcto (de 0 a 10¹⁵) y los datos de factura con caracteres raros. |
| `caja` | Libreta de caja y conciliación. |
| `dinero` | 500 operaciones aleatorias reproducibles: deriva 0,0000 pesos entre las fuentes; reparto proporcional exacto. |
| `semilla` | El inventario inicial se siembra una vez, completo o nada, sin duplicados, y no vuelve tras «Borrar todo». |
| `seguridad` | Texto con SQL, comillas y caracteres raros; PDF temporales privados; errores sin datos personales; un cierre fatal (fallo nativo) deja su traza en `fallo_nativo.log`. |
| `rendimiento` | Planes de consulta con índice y el cuadre de inventario con 5.000 productos y 100.000 movimientos. |
| `actualizador` | El reemplazo de archivos con marcha atrás, sobre una instalación de mentira. |
| `funcional` | Un día de tienda manejando solo pantallas y diálogos (producto, mercancía, cliente, venta a crédito, abono, devolución, caja), datos incompletos, borrados protegidos, avisos, cuadros de mensaje, la línea de estado del pago, la vista previa de impresiones con datos de ejemplo y las apariencias clara y oscura (paletas completas, contraste de lectura y que todos los apartados abran en cada una), el recolector de basura solo en el hilo principal y la regresión del cierre fatal al cambiar de apariencia y que no aparezcan ventanas sueltas al construir la ventana y que las baldosas de color estén en las cabeceras, tarjetas, diálogos y avisos; cambiar de apariencia se aplica al instante sin dejar colores del modo anterior. `DM_CAPTURAS=carpeta` deja una captura PNG por pantalla (sin texto: offscreen no tiene fuentes). |
| `interfaz` | La ventana completa en modo `offscreen`: abrir los 10 apartados, vender (con doble clic), devolver, editar un producto vendido. |

## Lo que las pruebas NO cubren

- **El aspecto visual** (colores, alineación, texto cortado), la **impresión real** y la vista
  previa en PDF. Hay que mirarlos a mano.
- El **instalador y el actualizador reales** (ver `docs/actualizacion.md`).
- **Linux/macOS**: DM es solo para Windows (`winreg`, `taskkill`); el CI corre las pruebas en Windows.
- Concurrencia entre varias personas: DM es de un solo usuario. Sí se prueba una base
  bloqueada por otro programa y las tareas de fondo.

## Escribir una prueba nueva

Copia el patrón de cualquier suite: un `escenario_xx()` que llame a `arrancar_base()`, use los
controladores y compruebe con `revisar(condicion, "qué se espera")`; regístralo en
`ESCENARIOS` y termina el archivo con `arnes.ejecutar(__file__, ESCENARIOS, "TITULO")`. Una
prueba nueva debe **fallar** sin el cambio que verifica; si pasa siempre, no prueba nada.
