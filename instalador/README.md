# Cómo generar el instalador de Bluss

## Lo que hace falta una sola vez

```bat
venv\Scripts\python -m pip install pyinstaller pyzipper
winget install --id JRSoftware.InnoSetup -e
```

## Generar

```bat
venv\Scripts\python scripts\empaquetar.py
```

Deja tres cosas en `dist\`:

- **`Bluss\`** — la aplicación suelta. Se copia a cualquier Windows de 64 bits y
  funciona sin instalar Python.
- **`BlussInstalador-1.0.0.exe`** — el instalador con asistente: crea accesos
  directos en el escritorio y el menú inicio, y aparece en «Aplicaciones
  instaladas» para desinstalar.
- **`LEEME-ANTES-DE-INSTALAR.txt`** — hay que entregarlo **junto** al instalador.

## El aviso de Windows al instalar

El instalador no está firmado digitalmente, así que Windows muestra la pantalla
azul «Windows protegió su PC — Editor desconocido» antes de dejarlo abrir. Se
pasa con **Más información → Ejecutar de todas formas**.

Firmar el ejecutable quitaría el aviso, pero requiere un certificado de firma de
código de pago anual. Mientras no lo haya, la vía es explicarlo, y por eso hay
dos textos:

- **`LEEME-ANTES-DE-INSTALAR.txt`** se copia a `dist\` al empaquetar. Es el que
  importa: el aviso de Windows aparece *antes* que nada que pueda decir el
  instalador, así que la explicación tiene que llegar por fuera. **Entrégalo
  siempre con el `.exe`.**
- **`aviso-editor.txt`** lo muestra el propio asistente en su primera página,
  para quien ya pasó el aviso y se quedó con la duda.

En equipos con **Smart App Control** activado (viene así en algunos Windows 11
nuevos) el bloqueo no ofrece la opción de continuar. El LÉEME explica cómo
desactivarlo y advierte de que esa acción no se puede deshacer sin reinstalar
Windows.

### Opciones

| Comando | Qué hace |
|---|---|
| `python scripts\empaquetar.py` | Ejecutable + instalador |
| `python scripts\empaquetar.py --solo-exe` | Solo el ejecutable, sin instalador |
| `python scripts\empaquetar.py --zip` | Además, un ZIP cifrado con AES |

## El ZIP cifrado

La contraseña **no está escrita en ningún archivo del repositorio**, a propósito:
lo que entra en el historial de git no se puede borrar del todo después.

Se puede dar de dos formas:

```bat
rem 1) Que la pida por teclado (no se ve al escribirla)
venv\Scripts\python scripts\empaquetar.py --zip

rem 2) Por variable de entorno, para no teclearla cada vez
set BLUSS_ZIP_PASSWORD=la-que-sea
venv\Scripts\python scripts\empaquetar.py --zip
```

Se abre con 7-Zip, WinRAR o el propio Explorador de Windows pidiendo la
contraseña.

## Al subir la versión

Cambiar `VersionApp` en `instalador\bluss.iss`. El nombre del instalador la
lleva incorporada, así que quedan separados por versión en `dist\`.

## Qué NO toca el desinstalador

Los datos del usuario, y es a propósito:

- La base de datos, en `%LOCALAPPDATA%\Bluss\bluss.db`
- Las copias de seguridad, en `Documentos\Bluss\Copias de seguridad\`

Quien desinstala casi siempre quiere reinstalar, y borrarle los datos de paso
sería destruirle el trabajo.
