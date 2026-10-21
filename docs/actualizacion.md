# Actualizador e instalador

## Cómo funciona

DM **no se actualiza por Internet**. El actualizador (`DM_Actualizar-X.Y.Z.exe`) es un único
`.exe` que lleva **dentro** la versión nueva ya compilada; al abrirlo:

1. busca dónde está instalado DM (la entrada de desinstalación que deja Inno Setup, o las
   carpetas habituales);
2. cierra DM si está abierto (`taskkill`);
3. copia los archivos nuevos sobre la instalación;
4. vuelve a abrir DM.

Como no descarga nada, no hay descargas incompletas, ni redirecciones, ni servidor al que
engañar: **el paquete es el propio archivo que se entrega**. Pide permisos de administrador
porque DM normalmente queda en `Archivos de programa`.

## Qué no toca

La base de datos (`%LOCALAPPDATA%\DM`) y las copias de seguridad (`Documentos`) viven
**fuera** de la carpeta de instalación, así que ni actualizar ni desinstalar ni reinstalar
los tocan. Tampoco toca lo que no es del paquete (por ejemplo `unins000.exe`, el
desinstalador).

## Qué pasa si falla (probado en `tests/actualizador.py`)

La copia antigua **borraba lo viejo y luego copiaba lo nuevo**: con un disco lleno, un
antivirus o un archivo bloqueado a mitad, `DM.exe` quedaba en la versión nueva y `_internal`
a medias (se reprodujo: solo quedaba un `.dll` suelto y el programa no abría). Ahora:

1. lo viejo se **aparta** (un renombrado, no una copia) a `.dm_respaldo_actualizacion`;
2. se copia lo nuevo;
3. solo cuando todo está en su sitio se descarta lo apartado;
4. si algo falla, se **quita lo nuevo y se devuelve lo viejo**, anotando qué pasos se hicieron
   de verdad para no borrar nunca un original que no se movió. Si ni la marcha atrás se puede,
   lo apartado **no se borra**: queda ahí como única copia del programa anterior.

El aviso en pantalla dice que el programa quedó como estaba y que los datos no se tocaron, y
se vuelve a abrir el DM que seguía instalado.

## Integridad y autenticidad

- **No hay firma digital.** Windows muestra «editor desconocido» al abrir el instalador y el
  actualizador (ver `instalador/LEEME-ANTES-DE-INSTALAR.txt`).
- **No hay verificación de que el paquete sea el auténtico** más allá de entregarlo por un canal
  de confianza. Si algún día se distribuye por Internet, lo correcto es firmar los `.exe`
  con un certificado de firma de código y publicar el hash SHA-256 junto a la descarga.
- El actualizador no comprueba versiones (no impide «actualizar» a una más vieja). La versión
  va en el nombre del archivo (`config.VERSION`).

## Qué NO se probó

- La actualización real sobre una instalación hecha con Inno Setup (registro de Windows,
  `Archivos de programa`, permisos de administrador): se prueba la lógica de copia sobre una
  instalación de mentira en una carpeta temporal, no el `.exe` del actualizador.
- Desinstalar y reinstalar conservando los datos: lo asegura el diseño (los datos viven fuera),
  pero no se ejecutó un desinstalador.
- Firmar los ejecutables.

## Compilar y verificar

```bat
venv\Scripts\python -m pip install -r requirements-build.txt
venv\Scripts\python scripts\empaquetar.py
venv\Scripts\python scripts\verificar_empaquetado.py dist\DM
```

`verificar_empaquetado.py` comprueba que estén la plantilla de factura, los iconos y
QtWebEngine, que no viajen pruebas ni bases de datos, y que el `.exe` abra con una carpeta de
datos temporal (en modo `offscreen`), cree la base, siembre el inventario, escriba el registro
y siga vivo sin escribir nada dentro de su propia carpeta. El CI lo corre después de compilar.
