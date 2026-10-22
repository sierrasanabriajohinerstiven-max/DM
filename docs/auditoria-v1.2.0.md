# Auditoría integral de DM v1.2.0 — informe final

Rama: `audit/integral-v1.2.0` (sobre `main` y la rama `fix/revision-abonos-caja-cuadre`), 71 commits
pequeños, cada uno con su prueba. **No se hizo push ni se publicó nada.**
Base de datos real del usuario: **no se tocó** (se comprobó su tamaño y fecha antes y después de la prueba del instalador).

## A. Estado general

**Estado inicial.** Aplicación funcional con una sola suite (`tests/contrato.py`, 6 escenarios, todos
pasaban), un CI que no compilaba `facturas/` ni `tests/`, ninguna prueba de interfaz, migraciones,
respaldos, actualizador ni impresión, y sin forma de corregir una factura mal hecha.

**Estado final.** 17 suites, **1138 verificaciones, 0 fallos** (304 s, `python tests/todo.py`);
`ruff`, `bandit` (media/alta), `pip-audit` y `compileall -W error` limpios; el programa se compila
desde un checkout limpio (ejecutable 402 MB, actualizador 281 MB, instalador 125 MB), el `.exe` abre,
y el instalador se ejecutó de verdad (instalar, abrir, desinstalar sin perder datos, reinstalar).

**Principales riesgos encontrados** (todos corregidos): la impresión en papel **nunca funcionaba**;
restaurar una copia dañada **corrompía la base**; una actualización fallida dejaba el programa
**inservible**; una actualización de base interrumpida **impedía volver a abrir**; no se podía editar
un producto vendido por presentación; la deuda a crédito podía salir 1–3 pesos mal; y dos facturas
pedidas seguidas salían con los datos de **otro cliente**.

**Veredicto: _Apto con limitaciones_** (sección I).

## B. Errores corregidos

Gravedad: **C**rítica (pérdida de datos o función central inservible), **A**lta, **M**edia, **B**aja.
Cada uno se **reprodujo con una prueba antes de corregirlo** y la prueba quedó como regresión.

| # | G | Qué pasaba (causa raíz) | Corrección | Prueba |
|---|---|-------------------------|------------|--------|
| 1 | C | **Imprimir en papel nunca funcionaba.** `MotorFacturas.imprimir` conectaba `page().printFinished`, que en PySide6 6.7.2 solo existe en `QWebEngineView`: `AttributeError` justo después de aceptar el diálogo, dentro de un slot (solo iba al registro). `facturas/impresora.py` | Señal de la vista; impresión separada del diálogo (`imprimir_en`) | `documentos` L8 |
| 2 | C | **Restaurar una copia con una página dañada corrompía la base activa**: solo se comprobaba que tuviera las tablas. `backup_controller.py` | La copia debe pasar `integrity_check`; se escribe a un temporal, se verifica y se reemplaza con `os.replace` | `respaldos` B2 |
| 3 | C | **Un fallo a mitad de la restauración dejaba basura dentro de la base activa** (escribía directo sobre ella) | Mismo mecanismo atómico; los restos `.parcial` se limpian | `respaldos` B4, B13 |
| 4 | C | **El actualizador borraba lo viejo y luego copiaba lo nuevo**: con un disco lleno quedaba `DM.exe` nuevo y `_internal` con un solo `.dll` (reproducido). `actualizar.py` | Se aparta lo viejo, se copia lo nuevo y, si algo falla, se deshace (con registro de los pasos reales para no borrar un original) | `actualizador` U1–U4 |
| 5 | C | **Una migración interrumpida dejaba una tabla `*_nueva` y la app no volvía a abrir** (`table ventas_nueva already exists`). `database/db.py` | Se descartan esas tablas conocidas al arrancar y se rehace la migración | `migraciones` M3 |
| 6 | A | **No se podía editar un producto cuyas presentaciones ya se vendieron** (ni el nombre): la pantalla reenvía las presentaciones sin id, `editar` las borraba y recreaba y violaba la clave foránea de `venta_detalle`. `producto_controller.py` | Se actualizan en sitio (mismo id); a la que se quita se le suelta la referencia en ventas viejas (guardan su copia) | `inventario` I1, `interfaz` G5 |
| 7 | A | **Dos facturas pedidas seguidas fallaban y el PDF podía llevar los datos de otro cliente** (una sola página oculta reutilizada y callbacks sobre la misma señal) | Cola de un trabajo a la vez, con vigilante de tiempo | `documentos` L6, L7 |
| 8 | A | **Deuda de una venta a crédito con 1–3 pesos de más o de menos** (cada línea se redondeaba por separado; reproducido en el paso 21 de 500 operaciones aleatorias) | `repartir_proporcional` (mayor resto): suma exacta | `dinero` P1, P2 |
| 9 | A | **El listado de facturas seguía mostrando el saldo completo tras pagarlo con abonos** (23.000 vs 12.000 reales) | El pendiente sale de las deudas vivas, igual que cartera y dashboard | `coherencia` K1, K2 |
| 10 | A | **El recibo de un abono repartido en varias facturas decía «pendiente 0»** cuando quedaban 1.000 | El abono sin factura única se liga a ninguna y el recibo muestra la cuenta completa | `contrato` 3.7 |
| 11 | A | **Un factor de presentación negativo SUMABA stock al vender**; cero vendía sin descontar; NaN/∞/texto reventaban con `IntegrityError` | Validación numérica en ventas, inventario, productos, caja y abonos (`utils/numeros.py`) | `validacion` V1–V6 (197 verificaciones) |
| 12 | A | Restaurar/copiar con la base bloqueada **esperaba para siempre** (`Connection.backup` reintenta sin límite); guardar la copia de borrado encima de la propia base igual | Tope de 15 s con mensaje; rechazo explícito del destino igual a la base | `respaldos` B5, B11 |
| 13 | A | **`eliminar("..\\x.db")` borraba un archivo fuera de la carpeta de copias** (también restaurar/exportar) | Solo nombres planos `*.db` | `respaldos` B8 |
| 14 | A | Restaurar una copia de una versión anterior no funcionaba hasta reiniciar (`no such column`) | `init_db()` tras restaurar, con vuelta atrás si falla | `respaldos` B3 |
| 15 | A | La copia diaria se tomaba **después** de migrar: tras instalar una versión nueva no quedaba copia del estado anterior | `controllers/arranque.py`: copia, esquema, semilla | `migraciones` M6, M7 |
| 16 | M | Si el historial fallaba **después** de guardar, la pantalla decía «no se pudo» de una venta/abono que sí quedó (reintentar lo duplicaba) | `HistorialController.registrar` no lanza | `transacciones` T3 |
| 17 | M | Si faltaba la plantilla de factura, **no pasaba nada** (ni éxito ni error) | La falla se informa y no bloquea la cola | `documentos` L5 |
| 18 | M | «Limpiar conservando productos» dejaba **todo el inventario descuadrado** hasta reiniciar | Crea el saldo inicial en la misma transacción | `contrato` 3.10 |
| 19 | M | «Borrar todo» prometía DM vacío pero el siguiente arranque **volvía a sembrar 2.600 productos** con precios y stock inventados | La siembra es única por instalación (marca en `configuracion`) | `semilla` S4 |
| 20 | M | Total en letras: «Uno pesos», «Veintiuno pesos», «Un millón pesos»; **`IndexError` desde 10¹²** (el límite que permite la validación) | Apócope, «de pesos» y billones | `documentos` L1, L2 |
| 21 | M | Editar un apunte de caja inexistente **dejaba un apunte huérfano** | Valida y modifica el mismo registro | `contrato` 3.8 |
| 22 | M | `verificar_cuadre` tardaba **42 s** con 5.000 productos y daba falsos descuadres con decimales | Una consulta agrupada y tolerancia | `rendimiento` R3, `contrato` 3.9 |
| 23 | M | **Sin ningún índice** sobre claves foráneas: 48 ms por cliente con 30.000 ventas | 11 índices (`historial_cliente`: 2,39 s → 0,07 s) | `rendimiento` R1, R2 |
| 24 | M | Los PDF de vista previa quedaban en `%TEMP%` **con datos de clientes, con nombre predecible y para siempre** | Carpeta privada que se borra al cerrar; barrido de los viejos | `seguridad` X1, X2 |
| 25 | M | Los errores de base de datos **copiaban nombre, teléfono y documento al `registro.log`** | `hide_parameters=True` | `seguridad` X4 |
| 26 | M | Autocompletado externo: JSON que no es objeto, tipos raros, cuerpo de 5 MB leído entero y **dígitos no ASCII** que sí salían a la red | Solo cifras ASCII (≤20), lectura limitada a 1 MB, todo fallo se ignora | `inventario` I2 |
| 27 | M | Crear una copia que falla dejaba un `dm_*.db` vacío **en la lista de copias**; la carpeta de copias inutilizable rompía Configuración | Escritura a `.parcial` + renombrado; lista tolerante | `respaldos` B6, B14 |
| 28 | M | El pie de Facturas sumaba abonos y devoluciones como «facturado» | `ReciboController.totales` solo cuenta ventas | `devoluciones` D10, `interfaz` G4 |
| 29 | B | Un pedido con fecha ilegible se guardaba sin fecha y, al editar, **borraba la fecha que tenía** | Se rechaza | `validacion` V7 |
| 30 | B | 10 nombres duplicados en el inventario inicial (comparación sensible a mayúsculas) | Sin distinguir mayúsculas; gana el escrito a mano | `semilla` S5 |
| 31 | B | Borrar datos fallaba a medias con una tabla de nombre con comillas | Identificador escapado | `respaldos` B12 |
| 32 | B | `openpyxl` y `bcrypt` fijados en `requirements.txt` y **nunca importados** | Quitados; dependencias de ejecución y de empaquetado separadas | — |
| 33 | B | 14 imports sin usar, `zip` sin `strict`, `raise` sin `from`, escapes inválidos en cadenas (SyntaxWarning) | `ruff` configurado y limpio | CI |
| 34 | B | `tests/contrato.py` dejaba 6 carpetas temporales por ejecución | Las borra | — |
| 35 | M | **Los avisos verdes reventaban** (`RuntimeError: _Toast already deleted`) al mostrar uno nuevo después de que otro se desvaneciera (~3,5 s); abortaba el resto del manejador (p. ej. refrescar la pantalla). `interfaz/widgets/aviso.py` | Se descartan los avisos ya destruidos (`shiboken6.isValid`) | `funcional` H4 |
| 36 | B | Varios avisos a la vez se tapaban entre sí y podían salirse de la ventana | Apilado desde abajo con reacomodo, máximo 3 a la vez | `funcional` H5 |
| 37 | A | **La aplicación se cerraba sola (fallo nativo, código 139)** tras cambiar la apariencia: la ventana descartada quedaba como basura cíclica de Python y el recolector la destruía desde un hilo de fondo (se vio en `fallo_nativo.log`: `Garbage-collecting` en el hilo que carga Inicio). Reproducido a propósito (3 de 3 caídas sin el arreglo, 0 de 3 con él). `interfaz/ventana_principal.py`, `interfaz/app.py` | Qt destruye la ventana vieja en el hilo de la interfaz (`WA_DeleteOnClose`) y el recolector automático solo corre en el hilo principal (temporizador) | `funcional` H13, H14 |
| 38 | M | **Ventanitas sueltas parpadeaban** al construir la ventana principal (al abrir DM y, más visible, al cambiar de apariencia): cada una de las 9 tablas se mostraba un instante como ventana propia con barra de título porque su `QStackedLayout` se creaba sin widget padre. `interfaz/widgets/tabla.py` (el primer diagnóstico, la animación de Windows, no era la causa principal; también se apagan esas animaciones durante el cambio) | El layout nace dentro de su contenedor | `funcional` H15 (antes: 9 ventanas sueltas; ahora: 0) |
| 39 | B | Un cierre fatal no dejaba ninguna pista (no pasa por `sys.excepthook`) | `faulthandler` escribe la traza en `fallo_nativo.log` | `seguridad` X5 |

Además se **verificó sin hallar defectos**: atomicidad de ventas y abonos ante excepciones, commit que
falla y cierre del proceso con `os._exit` a mitad (T1, T2, T4, T5); migración de una base real de la
versión anterior (M1, M2, M4, M5); bordes del plazo de 15 días y del semáforo (K4); bordes de fechas del
dashboard (K5); contenido, paginación (24/25/60 líneas) y escape de la factura y del recibo de abono
(L3, L4); listados imprimibles con 300 filas (L9); hilos de fondo (G6); venta completa y doble clic (G2).

## Funcionalidad nueva

- **Devoluciones y anulaciones** (`docs/devoluciones.md`): documento aparte con su número, valor a precio de
  factura, baja primero la deuda y el resto es reembolso, el inventario vuelve con un movimiento propio,
  una sola transacción, historial, pantalla (diálogo con vista previa del dinero) y filtros.
- **Conciliación de caja** de solo lectura (`docs/caja.md`).
- `verificar_integridad()`, `scripts/verificar_empaquetado.py`, `tests/todo.py`, CI de tres trabajos.

## C. Pruebas ejecutadas

`python tests/todo.py` (cada escenario en su proceso, base temporal): **17 suites, 1138 verificaciones, 0 fallos, 304 s**.

| Suite | Verificaciones | Suite | Verificaciones |
|-------|---:|-------|---:|
| contrato | 53 | coherencia | 43 |
| validacion | 197 | documentos | 86 |
| transacciones | 20 | caja | 24 |
| migraciones | 85 | dinero | 11 |
| respaldos | 100 | semilla | 18 |
| inventario | 53 | seguridad | 33 |
| devoluciones | 104 | rendimiento | 13 |
| interfaz | 61 | actualizador | 24 |

Otros comandos ejecutados, todos con resultado limpio:

```
python -W error -m compileall -q config.py main_qt.py controllers database interfaz models scripts utils actualizador facturas tests
ruff check .                                   # All checks passed
bandit -q -r ... -ll                           # exit 0 (sin hallazgos medios/altos)
pip-audit -r requirements.txt -r requirements-build.txt --no-deps --disable-pip   # sin vulnerabilidades conocidas
python scripts/empaquetar.py                   # desde un checkout limpio: ejecutable + actualizador + instalador (Inno Setup)
python scripts/verificar_empaquetado.py dist/DM   # contenido y arranque: TODO BIEN
```

**Carga:** 5.000 productos, 3.000 clientes, 30.000 ventas, 104.000 líneas: dashboard 0,27 s, cartera 0,24 s,
historial de un cliente ~1 ms, cuadre de inventario 0,3 s, copia de la base 0,07 s. El listado completo de
facturas (30.000) tarda ~4 s y el de movimientos (109.000) ~2,5 s: no hay paginación.

**Prueba del instalador real** (instalador de prueba, por usuario, en una carpeta temporal; DM no estaba
instalado): instala en 20 s y crea la entrada de desinstalación; el `.exe` instalado pasa la verificación;
desinstala y **la base de datos queda idéntica (misma huella SHA-256)**; reinstala y abre con esos datos
(`integrity_check = ok`, 2.590 productos); no queda clave de registro ni carpeta.

## D. Seguridad

- **Herramientas:** `bandit` (0 hallazgos medios/altos; 18 bajos revisados: `subprocess` con ejecutables
  fijos —`explorer`, `taskkill`, el compilador— y sin datos externos), `ruff`, `pip-audit`.
- **Confirmadas y corregidas:** borrado/lectura fuera de la carpeta de copias por nombre con `..` (#13);
  datos de clientes en `%TEMP%` (#24) y en el registro (#25); dígitos no ASCII hacia la red (#26);
  identificador SQL sin escapar al vaciar (#31).
- **Revisadas sin hallazgo:** consultas SQL (todo va por parámetros del ORM; texto con SQL, comillas y
  caracteres de control se guarda literal: `seguridad` X3); la plantilla de factura escapa todo con `esc()`
  antes de `innerHTML` (leída y comprobada con un nombre `<b>…</b>`); no hay `eval`/`exec`/`pickle`; permisos
  de `%LOCALAPPDATA%\DM` y de la carpeta de copias: solo el usuario, Administradores y SYSTEM.
- **Riesgos pendientes:** la base y las copias **no están cifradas**; el instalador y el actualizador
  **no están firmados** y no hay verificación de autenticidad del paquete; el actualizador cierra DM con
  `taskkill /F`.

## E. Integridad de datos

- **Ventas, inventario, cartera y caja:** la misma cifra sale igual por 5 caminos (cartera, dashboard,
  listado de facturas, cartera impresa, conciliación) y `facturado − devuelto = cobrado + abonos − reembolsos +
  pendiente` se cumple tras cada uno de 500 pasos aleatorios (deriva medida: 0,0000 pesos).
- **Atomicidad:** excepción a mitad de venta, commit que falla, historial caído, base bloqueada y proceso
  muerto a la fuerza: la base queda sana, sin filas a medias y el consecutivo no se gasta.
- **Migraciones:** una base de la versión anterior (esquema real) conserva cada dato, queda igual a una nueva,
  pasa `integrity_check` y `foreign_key_check`, la migración es idempotente y sobrevive a una interrupción.
- **Copias y restauraciones:** copias corruptas, truncadas, ajenas, de versión vieja, con disco lleno, con
  la base bloqueada, con rutas peligrosas, rotación y limpieza de restos (13 escenarios).
- **Decisión sobre `Float`** (`docs/dinero.md`): no se migra el esquema (los importes son pesos enteros y el
  único error de dinero era de redondeo, corregido); hay un plan por si algún día hay descuentos en porcentaje
  o impuestos.

## F. Instalación y actualización

- **Empaquetado desde un checkout limpio:** correcto; no faltan módulos propios (las 47 advertencias de
  PyInstaller son módulos de POSIX y opcionales de `setuptools`).
- **`.exe`:** verificado (plantilla, iconos, QtWebEngine, QtPdf presentes; nada de pruebas ni bases de datos;
  abre, siembra, escribe el registro y no escribe en su carpeta).
- **Instalador:** ejecutado de verdad (ver sección C).
- **Actualizador:** la lógica de copia con marcha atrás se probó sobre una instalación de mentira (fallo a
  mitad, archivo bloqueado, paquete dañado, sin instalación, éxito). **El `.exe` del actualizador se compiló
  pero no se ejecutó**: pide permisos de administrador y cierra cualquier `DM.exe`, incluido uno abierto por
  el usuario.
- No se descarga nada: el paquete es el propio archivo (`docs/actualizacion.md`).

## G. Pendientes y por qué

1. **El CI no se ejecutó en GitHub desde aquí.** Se validó la sintaxis de los flujos y se ejecutaron
   localmente los mismos comandos de cada trabajo; la compilación del instalador en el CI depende de que
   `choco install innosetup` funcione en el ejecutor.
2. **No se probó en Linux ni macOS** (DM es solo para Windows).
3. **Impresión física** no verificada (no hay impresora): se probó la ruta completa de impresión hacia un PDF
   y la salida se miró como imagen.
4. **Aspecto visual en pantalla real:** las pruebas de interfaz usan el modo `offscreen` (sin fuentes del
   sistema); verifican comportamiento, no colores, alineaciones ni texto cortado.
5. **Devoluciones sin impresión**: la plantilla no tiene formato; el movimiento queda registrado y avisa.
6. **Reembolso en caja** no se registra solo (decisión documentada).
7. **Sin paginación** en listados de 30.000 facturas (~4 s).
8. **Dos DM abiertos a la vez** sobre la misma base: no se probó más allá de «base bloqueada».
9. **Firma de código y verificación de autenticidad** de instalador y actualizador.
10. **Una copia de una versión más nueva** que el programa no se detecta al restaurar.
11. **`pytest-qt`** no se usó: las pruebas de interfaz usan `QtTest` y un arnés propio sin dependencias nuevas.

## H. Archivos

**Creados:** `controllers/arranque.py`, `controllers/devolucion_controller.py`, `models/devolucion.py`,
`interfaz/dialogos/devolucion.py`, `utils/numeros.py`, `utils/temporales.py`, `pyproject.toml`,
`requirements-build.txt`, `scripts/verificar_empaquetado.py`, `docs/` (caja, devoluciones, dinero, respaldos,
actualizacion, pruebas, este informe) y en `tests/`: `_arnes`, `todo`, `actualizador`, `caja`, `coherencia`,
`devoluciones`, `dinero`, `documentos`, `interfaz`, `inventario`, `migraciones`, `rendimiento`, `respaldos`,
`seguridad`, `semilla`, `transacciones`, `validacion` y `fixtures/esquema_stith.sql`.

**Modificados:** los controladores y modelos de las secciones B (cada cambio justificado en su fila),
`database/db.py` (migraciones, índices, integridad), `facturas/impresora.py`, `actualizador/actualizar.py`,
`main_qt.py`, las pantallas de Facturas/Historial/Vender y los diálogos que usan temporales o tenían
imports sin usar, `requirements.txt`, los flujos de CI, `README.md` e `instalador/README.md`.

**Eliminados:** ninguno (en `requirements.txt` se quitaron dos dependencias; no se borró ningún archivo).

## I. Veredicto: **Apto con limitaciones**

Las comprobaciones críticas definidas se superaron con resultados reales: no hay fallos críticos
conocidos sin resolver, el dinero cuadra por todos los caminos, las copias y restauraciones resisten
los fallos probados, y el programa se compila, se instala, abre y se desinstala conservando los datos.

Las limitaciones son de **verificación y de alcance**, no defectos conocidos: el CI no corrió en
GitHub, el actualizador real y la impresión en papel no se ejecutaron, lo visual no se puede
afirmar desde pruebas sin pantalla, y quedan decisiones de producto abiertas (impresión de
devoluciones, firma de los instaladores, cifrado de las copias). No se afirma que la aplicación
esté libre de errores: se afirma lo que se midió.
