# Auditoría integral de DM v1.2.0: 36 errores corregidos, devoluciones y 17 suites de pruebas

Rama `audit/integral-v1.2.0` → `main`. 71 commits pequeños, cada corrección con su prueba de regresión
(primero se reprodujo el fallo, luego se corrigió). Informe completo: `docs/auditoria-v1.2.0.md`.

## Qué corrige (lo más grave)

- **Imprimir en papel nunca funcionaba** (`printFinished` conectado en el objeto equivocado).
- **Restaurar una copia dañada corrompía la base**; un fallo a mitad dejaba basura en ella; con la base bloqueada se esperaba para siempre.
- **El actualizador dejaba el programa inservible** si fallaba a mitad; ahora deshace.
- **Una actualización de base interrumpida impedía volver a abrir la app.**
- **No se podía editar un producto vendido por presentación** (clave foránea).
- **Dinero:** deuda a crédito con 1–3 pesos de más o de menos; listado de facturas con saldo viejo tras abonos; recibo de abono con saldo 0 incorrecto.
- **Dos facturas pedidas seguidas fallaban y podían salir con los datos de otro cliente.**
- Validación de números (NaN, infinito, factor negativo que *sumaba* stock), nombres de copia con `..`, PDF con datos de clientes en `%TEMP%`, datos personales en el registro, y más (tabla completa en el informe).

## Qué agrega

- **Devoluciones y anulaciones** (`docs/devoluciones.md`): documento aparte con su número, baja primero la deuda, el resto es reembolso, el inventario vuelve; diálogo con vista previa del dinero.
- Conciliación de caja de solo lectura, chequeo de integridad al arrancar, índices (cuadre de inventario 42 s → 0,3 s), verificador de empaquetado.
- CI en tres trabajos (calidad / pruebas en Windows / compilar y verificar) y `tests/todo.py`.

## Verificación

- `python tests/todo.py`: 17 suites, 1091 verificaciones, 0 fallos (280 s).
- `ruff`, `bandit -ll`, `pip-audit` y `compileall -W error` limpios.
- Compilación completa desde un checkout limpio; el `.exe` abre; **instalador ejecutado** (instalar, abrir, desinstalar sin perder datos, reinstalar).

## Qué NO está verificado (revisar antes de fusionar)

- [ ] El CI **no se ha ejecutado en GitHub** (comandos probados localmente; lo frágil es `choco install innosetup`).
- [ ] El `.exe` del actualizador no se ejecutó (pide administrador y cierra DM).
- [ ] Impresión en impresora física y aspecto visual en pantalla real (las pruebas de interfaz son `offscreen`).
- [ ] Las devoluciones aún no se pueden imprimir (la plantilla no tiene formato).

## Cambios que conviene conocer

- `requirements.txt` ahora solo tiene dependencias de ejecución; las de empaquetado van en `requirements-build.txt`. Se quitaron `bcrypt` y `openpyxl` (no se usaban).
- La copia diaria ahora se toma **antes** de migrar la base.
- «Borrar todo» ya no vuelve a sembrar el inventario de ejemplo.
- Migración automática: nuevas tablas `devoluciones`/`devolucion_detalle`, columnas `deudas.monto_devuelto`, `recibos.devolucion_id` e índices (probada con una base real de la versión anterior).
