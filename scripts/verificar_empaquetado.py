"""Comprueba que una compilacion de DM (carpeta `dist\\DM`) es completa y ARRANCA.

    python scripts\\verificar_empaquetado.py [ruta\\a\\dist\\DM]

Lo que mira:
  1. que esten los archivos que la aplicacion necesita (plantilla de factura, iconos,
     QtWebEngine para imprimir) y que NO viajen cosas que no son del programa
     (pruebas, bases de datos, entorno virtual, carpeta de git);
  2. que el .exe abra: se lanza con una carpeta de datos temporal (DM_DATA_DIR) y en
     modo offscreen (sin ventana), y se espera a que cree la base, escriba el registro y
     siga vivo unos segundos sin caerse;
  3. que no escriba nada dentro de su propia carpeta de instalacion (en Archivos de
     programa no se puede escribir: todo lo suyo va a AppData y Documentos).

Solo usa la biblioteca estandar. Sale con codigo 0 si todo esta bien. Es lo que corre el
CI despues de compilar; tambien sirve a mano antes de entregar un instalador.
"""
from __future__ import annotations

import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

# Archivos que tienen que estar dentro de la carpeta de la aplicacion compilada.
IMPRESCINDIBLES = [
    "DM.exe",
    "_internal/assets/factura/factura.html",
    "_internal/assets/factura/factura.js",
    "_internal/assets/factura/factura.css",
    "_internal/assets/factura/factura_logo.js",
    "_internal/assets/icono.ico",
    "_internal/assets/icono.png",
    "_internal/assets/logo_factura.png",
    "_internal/assets/logo_emblema.png",
    # QtWebEngine: genera el PDF y la impresion de las facturas (vista oculta)
    "_internal/PySide6/QtWebEngineProcess.exe",
]

# Nada de esto debe viajar dentro de lo que se instala.
PROHIBIDOS = ["tests", "venv", ".git", ".github", "docs", "scripts", "dist", "build", "__pycache__"]
PROHIBIDAS_EXTENSIONES = {".db", ".sqlite", ".sqlite3", ".log", ".env", ".pem", ".key"}


def _mirar_contenido(app: Path) -> list[str]:
    errores = [f"falta {r}" for r in IMPRESCINDIBLES if not (app / r).exists()]
    # Carpetas que no son del programa, solo en la raiz de la aplicacion y de _internal
    # (una libreria puede traer su propia carpeta `tests`; eso no es nuestro).
    for base in (app, app / "_internal"):
        if base.exists():
            for hijo in base.iterdir():
                if hijo.name.lower() in PROHIBIDOS:
                    errores.append(f"no deberia viajar: {hijo.relative_to(app)}")
    for ruta in app.rglob("*"):
        if ruta.is_file() and ruta.suffix.lower() in PROHIBIDAS_EXTENSIONES:
            errores.append(f"no deberia viajar: {ruta.relative_to(app)}")
    return errores


def _hay_productos(base: Path) -> bool:
    try:
        con = sqlite3.connect(f"file:{base}?mode=ro", uri=True, timeout=1)
        try:
            return con.execute("SELECT COUNT(*) FROM productos").fetchone()[0] > 0
        finally:
            con.close()
    except sqlite3.Error:
        return False        # la base aun se esta creando o esta ocupada: seguir esperando


def _arrancar(app: Path, espera: int = 60, vivo: int = 10) -> list[str]:
    errores = []
    datos = Path(tempfile.mkdtemp(prefix="dm_verificar_"))
    antes = {p.relative_to(app) for p in app.rglob("*")}
    entorno = {**os.environ, "DM_DATA_DIR": str(datos), "QT_QPA_PLATFORM": "offscreen"}
    proceso = subprocess.Popen([str(app / "DM.exe")], env=entorno, cwd=str(app),
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        limite = time.time() + espera
        base, registro = datos / "dm.db", datos / "registro.log"
        while time.time() < limite:
            if proceso.poll() is not None:
                errores.append(f"DM.exe se cerro solo con codigo {proceso.returncode} antes de terminar de arrancar")
                break
            if base.exists() and registro.exists() and "Iniciando DM" in registro.read_text(encoding="utf-8", errors="replace"):
                # la siembra del inventario ocurre despues de ese mensaje y en un equipo lento
                # tarda mas de unos segundos: esperar a que haya productos, no un tiempo fijo
                while time.time() < limite and proceso.poll() is None and not _hay_productos(base):
                    time.sleep(0.5)
                break
            time.sleep(0.5)
        else:
            errores.append(f"en {espera} s no aparecieron la base de datos y el registro")

        if not errores:
            fin = time.time() + vivo
            while time.time() < fin:
                if proceso.poll() is not None:
                    errores.append(f"DM.exe se cayo a los pocos segundos de abrir (codigo {proceso.returncode})")
                    break
                time.sleep(0.5)

        if base.exists():
            con = sqlite3.connect(f"file:{base}?mode=ro", uri=True)
            try:
                tablas = {f[0] for f in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                for t in ("productos", "clientes", "ventas", "deudas", "devoluciones"):
                    if t not in tablas:
                        errores.append(f"la base creada no tiene la tabla {t}")
                if "productos" in tablas and con.execute("SELECT COUNT(*) FROM productos").fetchone()[0] == 0:
                    pista = ""
                    if registro.exists():
                        lineas = [l for l in registro.read_text(encoding="utf-8", errors="replace").splitlines() if "embr" in l or "ERROR" in l]
                        pista = " | registro: " + " / ".join(l[:160] for l in lineas[-3:])
                    errores.append("el primer arranque no sembro el inventario inicial" + pista)
                if con.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    errores.append("la base recien creada no pasa integrity_check")
            finally:
                con.close()
        if registro.exists():
            texto = registro.read_text(encoding="utf-8", errors="replace")
            for linea in texto.splitlines():
                if " CRITICAL " in linea or "Traceback" in linea:
                    errores.append(f"el registro de arranque tiene un error: {linea[:150]}")
                    break
    finally:
        if proceso.poll() is None:
            proceso.terminate()
            try:
                proceso.wait(15)
            except subprocess.TimeoutExpired:
                proceso.kill()
        time.sleep(1)
        despues = {p.relative_to(app) for p in app.rglob("*")}
        nuevos = sorted(str(p) for p in despues - antes if "__pycache__" not in str(p))
        if nuevos:
            errores.append(f"el programa escribio dentro de su propia carpeta: {nuevos[:3]}")
        shutil.rmtree(datos, ignore_errors=True)
    return errores


def main() -> int:
    app = Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ / "dist" / "DM"
    if not (app / "DM.exe").exists():
        print(f"No encuentro {app / 'DM.exe'}. Compila primero (scripts\\empaquetar.py).")
        return 2
    print(f"Verificando {app}")
    errores = _mirar_contenido(app)
    print(f"  contenido: {'FALLA' if errores else 'ok'}")
    if not errores:
        arranque = _arrancar(app)
        errores += arranque
        print(f"  arranque:  {'FALLA' if arranque else 'ok'}")
    for e in errores:
        print("  -", e)
    print("VERIFICACION: " + ("CON FALLOS" if errores else "TODO BIEN"))
    return 1 if errores else 0


if __name__ == "__main__":
    raise SystemExit(main())
