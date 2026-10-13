# DM

Aplicación de escritorio para Windows para llevar una tienda: inventario,
ventas y facturas, clientes y fiados, caja, pedidos y copias de seguridad.
Hecha en Python con PySide6 y SQLite (SQLAlchemy).

## Tecnologías

- Python 3.11 o superior
- PySide6 (interfaz)
- SQLAlchemy sobre SQLite (datos locales)
- bcrypt, openpyxl
- PyInstaller + Inno Setup (instalador y actualizador)

## Desarrollo local

```bat
python -m venv venv
venv\Scripts\python -m pip install -r requirements.txt
venv\Scripts\python main_qt.py
```

`iniciar.bat` hace lo mismo y prepara el entorno solo la primera vez.

Los datos (base de datos, copias de seguridad, registro) se guardan fuera de
la carpeta del programa; ver `config.py`. La base de datos no se versiona.

## Pruebas

```bat
venv\Scripts\python tests\contrato.py
```

Ejecuta los ejemplos numéricos del negocio sobre bases de datos temporales
(no toca la real). Termina con código 0 si todo se cumple.

## Empaquetar

La versión sale de `config.VERSION`; súbela antes de empaquetar.

```bat
venv\Scripts\python scripts\empaquetar.py
```

Genera en `dist\` el instalador (máquina nueva) y el actualizador (máquina que
ya tiene DM). Detalles en `instalador\README.md`. La contraseña del ZIP cifrado
opcional se lee de la variable de entorno `DM_ZIP_PASSWORD`; nunca se escribe
en el código.

## Seguridad

- No hay claves, tokens ni contraseñas en el repositorio; `.gitignore` excluye
  bases de datos, entornos virtuales y resultados de compilación.
- La única consulta a Internet es la búsqueda opcional por código de barras en
  Open Food Facts (solo dígitos, host fijo, con tiempo límite).
- Las operaciones de borrado masivo piden confirmación escrita y una copia
  obligatoria antes de borrar.
- Mantén `requirements.txt` fijado y revísalo con `pip-audit`.

## Limitaciones conocidas

- Es una aplicación local de un solo equipo: no hay servidor ni acceso remoto.
- La base de datos no está cifrada; protege el equipo y las copias de seguridad.
