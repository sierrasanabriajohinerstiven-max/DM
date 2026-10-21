# Copias de seguridad y restauración

## Qué hay

- **Automática**: una por día, al abrir DM. Se guardan las 15 últimas; las demás se borran
  solas. Se toma **antes** de actualizar la base (ver «Al actualizar de versión»).
- **Manual**: desde Configuración. No se borra sola.
- **Importada**: una copia traída de otro lugar (una USB, la nube). No se borra sola.
- **Previa a restaurar**: la que DM guarda justo antes de restaurar o de borrar datos.
  No se borra sola.

Viven en `Documentos\Copias de seguridad` con el nombre `dm_<tipo>_AAAA-MM-DD_HHMMSS.db`.
La base en uso está en `%LOCALAPPDATA%\DM\dm.db`. Una copia es una base de datos
completa de SQLite: se hace con la API de respaldo en caliente, que es consistente
aunque el programa esté abierto.

## Cómo se restaura (y por qué es seguro)

`BackupController.restaurar` sigue este orden; **cualquier fallo antes del paso 4 deja la
base actual exactamente como estaba**:

1. La copia elegida tiene que ser una base de DM, legible y **sana por dentro**
   (`PRAGMA integrity_check`); no basta con que tenga las tablas.
2. Se guarda una copia **previa** del estado actual.
3. La copia elegida se escribe en un archivo temporal junto a la base y se vuelve a verificar.
4. El temporal reemplaza a la base con `os.replace` (una sola operación atómica). Si otro
   programa tiene la base abierta, el reemplazo falla sin tocar nada y DM lo explica.
5. Se borran los archivos de diario de la base anterior, para que SQLite no intente
   «recuperarlos» sobre la restaurada.
6. Se actualiza el esquema de la base restaurada (puede venir de una versión anterior) y,
   si eso falla, se vuelve a lo de antes.

Después hay que cerrar y abrir DM para que las pantallas muestren los datos restaurados.

## Nombres y rutas

Las operaciones sobre una copia (`restaurar`, `eliminar`, `exportar`) solo aceptan el
**nombre de un archivo `.db` de la carpeta de copias**. Un nombre con `..`, barras o una ruta
absoluta se rechaza (antes `eliminar("..\\x.db")` borraba un archivo fuera de la carpeta).

## Fallos que se prueban (`tests/respaldos.py`)

Copias corruptas, truncadas, vacías o de otro programa; una copia de una versión anterior;
la copia que se corta a mitad; la base bloqueada por otro programa (se espera 15 s y se
informa, antes esperaba para siempre); disco lleno al crear, exportar e importar (no quedan
archivos a medias, que antes aparecían como «copias» en la lista); nombres con rutas;
rotación de las automáticas (las manuales, importadas y previas nunca se borran);
borrado de datos con un destino inválido o encima de la propia base; y tablas con comillas
en el nombre.

## Borrar datos

«Borrar todos los datos» y «Limpiar datos de prueba» **exigen** guardar antes una copia en
el lugar que se elija (y además dejan una previa). Si esa copia falla, no se borra nada.
Conservan la tabla de ajustes. «Limpiar» deja los productos con su stock y crea el asiento
de saldo inicial de cada uno, así el cuadre de inventario queda limpio sin reiniciar.
Tampoco se vuelve a sembrar el catálogo de ejemplo.

## Al actualizar de versión

Al abrir, DM toma la copia del día **antes** de migrar la base (`controllers/arranque.py`).
Así, si una migración saliera mal, existe una copia del estado anterior a actualizar. Si una
actualización se interrumpe a mitad (corte de luz), la siguiente apertura limpia las tablas
temporales y repite la migración desde cero.

## Límites

- La base y las copias **no están cifradas**.
- No hay copia automática fuera del equipo: para sobrevivir a un disco dañado hay que
  exportar copias a una USB o a la nube de vez en cuando.
- Una copia de una versión **más nueva** que el programa instalado no se detecta ni se bloquea.
