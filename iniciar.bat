@echo off
setlocal
cd /d "%~dp0"

rem --- Primer arranque: si no existe el entorno virtual, se crea solo. ---
if not exist "venv\Scripts\python.exe" (
    echo Primera vez que se abre Stith: preparando el programa...
    echo Esto tarda un par de minutos solo esta vez.
    echo.

    where python >nul 2>nul
    if errorlevel 1 (
        echo No se encontro Python instalado en este computador.
        echo Instala Python 3.11 o superior desde https://www.python.org/downloads/
        echo y marca la casilla "Add python.exe to PATH" durante la instalacion.
        pause
        exit /b 1
    )

    python -m venv venv
    if errorlevel 1 (
        echo No se pudo crear el entorno del programa. Revisa que Python
        echo este bien instalado e intenta de nuevo.
        pause
        exit /b 1
    )
)

rem --- Si el entorno existe pero le faltan las librerias (o quedo a medias
rem     de una instalacion anterior interrumpida), se instalan/completan. ---
"venv\Scripts\python.exe" -c "import PySide6" >nul 2>nul
if errorlevel 1 (
    echo Instalando lo que hace falta...
    "venv\Scripts\python.exe" -m pip install --upgrade pip >nul
    "venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo.
        echo Algo fallo instalando las librerias necesarias. Revisa tu
        echo conexion a internet e intenta abrir Stith de nuevo.
        pause
        exit /b 1
    )
)

start "" "venv\Scripts\pythonw.exe" main.py
