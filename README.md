# DM

Aplicación de escritorio para Windows para llevar una tienda: inventario,
ventas y facturas, devoluciones, clientes y fiados, caja, pedidos y copias de
seguridad. Hecha en Python con PySide6 y SQLite (SQLAlchemy).

## Tecnologías

- Python 3.11 o superior (el CI usa 3.12)
- PySide6 (interfaz) y SQLAlchemy sobre SQLite (datos locales)
- PyInstaller + Inno Setup (instalador y actualizador)

## Desarrollo local

```bat
python -m venv venv
venv\Scripts\python -m pip install -r requirements.txt
venv\Scripts\python main_qt.py
```

`iniciar.bat` hace lo mismo y prepara el entorno solo la primera vez.

Los datos (base de datos, registro) se guardan en `%LOCALAPPDATA%\DM`; las copias
de seguridad en `Documentos\Copias de seguridad`. Nada va dentro de la carpeta del
programa. La variable de entorno `DM_DATA_DIR` lo cambia todo a otra carpeta (así
funcionan las pruebas, que nunca tocan la base real). La base de datos no se versiona.

## Pruebas

```bat
venv\Scripts\python tests\todo.py            :: todas las suites (~3-4 min)
venv\Scripts\python tests\todo.py --rapido   :: sin las más lentas (~1,5 min)
venv\Scripts\python tests\todo.py caja dinero :: solo esas
venv\Scripts\python tests\contrato.py        :: una suite suelta (cada una se puede correr sola)
```

Cada suite corre cada escenario en su propio proceso, con una base de datos
temporal que se borra al terminar. Qué cubre cada una, en [docs/pruebas.md](docs/pruebas.md).
Las pruebas de interfaz usan el modo `offscreen` de Qt (no abren ventanas) y **no
verifican el aspecto visual ni la impresión real**.

## Apariencia

DM abre en modo **oscuro**. En *Configuración → Apariencia* se elige Claro, Oscuro o
«Como Windows»; la elección queda en `apariencia.txt` dentro de la carpeta de datos y se aplica en el momento, sin cerrar el programa.
a abrir el programa. Todos los colores salen de `interfaz/tema.py` (dos paletas completas). Las
impresiones (facturas, recibos y listados) no cambian con la apariencia.

Para el análisis estático (lo mismo que corre el CI):

```bat
pip install ruff bandit
ruff check .
bandit -q -r config.py main_qt.py controllers database interfaz models scripts utils actualizador facturas -ll
```

## Empaquetar

La versión sale de `config.VERSION`; súbela antes de empaquetar.

```bat
venv\Scripts\python -m pip install -r requirements-build.txt
venv\Scripts\python scripts\empaquetar.py
venv\Scripts\python scripts\verificar_empaquetado.py dist\DM
```

Genera en `dist\` el instalador (máquina nueva) y el actualizador (máquina que
ya tiene DM). `verificar_empaquetado.py` comprueba que lo compilado esté completo
y que **abra** (con una carpeta de datos temporal). Detalles en
`instalador\README.md` y en [docs/actualizacion.md](docs/actualizacion.md). La
contraseña del ZIP cifrado opcional se lee de la variable de entorno
`DM_ZIP_PASSWORD`; nunca se escribe en el código.

## Qué hace cada cosa que conviene saber

- **Devoluciones y anulaciones:** [docs/devoluciones.md](docs/devoluciones.md)
- **Caja, dinero recibido y cuadre:** [docs/caja.md](docs/caja.md)
- **Dinero y decimales (por qué `Float`):** [docs/dinero.md](docs/dinero.md)
- **Copias de seguridad y restauración:** [docs/respaldos.md](docs/respaldos.md)
- **Actualizador:** [docs/actualizacion.md](docs/actualizacion.md)

## Seguridad y privacidad

- No hay claves, tokens ni contraseñas en el repositorio; `.gitignore` excluye
  bases de datos, entornos virtuales y resultados de compilación.
- La única consulta a Internet es la búsqueda opcional por código de barras en
  Open Food Facts: solo cifras ASCII, host fijo, 4 s de espera máxima, respuesta
  limitada a 1 MB y cualquier fallo se ignora sin afectar lo local.
- Las operaciones de borrado masivo piden confirmación escrita y una copia
  obligatoria antes de borrar.
- Los PDF de vista previa van a una carpeta temporal privada que se borra al cerrar.
- Los errores de base de datos no repiten nombres, teléfonos ni documentos en el registro.
- Dependencias fijadas (`requirements*.txt`) y auditadas cada semana con `pip-audit`.

## Limitaciones conocidas

- Es una aplicación local de un solo equipo: no hay servidor ni acceso remoto.
- La base de datos no está cifrada; protege el equipo y las copias de seguridad.
- El instalador y el actualizador no están firmados digitalmente: Windows muestra
  «editor desconocido». No hay verificación de autenticidad del paquete más allá de
  entregarlo por un canal de confianza.
- Las devoluciones no se pueden imprimir todavía (la plantilla no tiene formato).
- Los listados de facturas y de movimientos de inventario cargan todo el historial:
  con ~30.000 facturas el listado tarda unos 4 segundos.
