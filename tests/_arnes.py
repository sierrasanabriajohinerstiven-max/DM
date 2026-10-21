"""Arnes comun de las suites de prueba de DM.

Cada escenario corre en su propio proceso, con una carpeta de datos temporal
(variable DM_DATA_DIR): nunca toca la base real de la tienda y no comparte
estado con los demas. Al terminar se borra la carpeta.

Una suite es un archivo con un diccionario ESCENARIOS = {clave: (titulo, funcion)}
y una linea final `arnes.ejecutar(__file__, ESCENARIOS, "TITULO")`.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

try:  # que los acentos y simbolos no revienten en la consola de Windows
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001
    pass

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

_FALLOS: list[str] = []

# Ningun escenario legitimo tarda tanto; si pasa, algo se esta esperando para siempre.
LIMITE_ESCENARIO_SEGUNDOS = 180


def revisar(condicion: bool, detalle: str) -> None:
    print(f"  {'  ok  ' if condicion else ' FALLA '} {detalle}")
    if not condicion:
        _FALLOS.append(detalle)


def casi(a: float, b: float, tol: float = 1.0) -> bool:
    return abs(float(a) - float(b)) <= tol


def arrancar_base() -> None:
    """Solo en el subproceso: la base ya apunta a la carpeta temporal."""
    from database.db import init_db

    init_db()


def _correr_uno(escenarios: dict, clave: str) -> int:
    titulo, fn = escenarios[clave]
    print(f"\n{titulo}")
    try:
        fn()
    except Exception:  # noqa: BLE001
        import traceback

        traceback.print_exc()
        _FALLOS.append(f"{titulo}: EXCEPCION")
    return 1 if _FALLOS else 0


def ejecutar(archivo: str, escenarios: dict, titulo_suite: str) -> None:
    """Punto de entrada de una suite. Sin argumentos corre todos los escenarios
    (cada uno en su proceso); con una clave corre solo ese, dentro del proceso."""
    if len(sys.argv) > 1 and sys.argv[1] in escenarios:
        raise SystemExit(_correr_uno(escenarios, sys.argv[1]))

    print(f"{titulo_suite}\n" + "=" * 55)
    fallidos = []
    for clave, (titulo, _fn) in escenarios.items():
        carpeta = tempfile.mkdtemp(prefix=f"dm_prueba_{clave}_")
        entorno = {**os.environ, "DM_DATA_DIR": carpeta, "PYTHONIOENCODING": "utf-8"}
        try:
            res = subprocess.run(
                [sys.executable, str(Path(archivo).resolve()), clave],
                env=entorno, capture_output=True, text=True, encoding="utf-8",
                timeout=LIMITE_ESCENARIO_SEGUNDOS,
            )
        except subprocess.TimeoutExpired:
            # Un escenario colgado (p. ej. una espera infinita) es un fallo, no un
            # motivo para dejar la suite entera esperando.
            print(f"\n{titulo}\n   FALLA  el escenario no termino en {LIMITE_ESCENARIO_SEGUNDOS} s (se cuelga)")
            fallidos.append(titulo)
            shutil.rmtree(carpeta, ignore_errors=True)
            continue
        print(res.stdout.rstrip())
        if res.stderr.strip():
            print(res.stderr.rstrip())
        if res.returncode != 0:
            fallidos.append(titulo)
        shutil.rmtree(carpeta, ignore_errors=True)

    print("\n" + "=" * 55)
    if fallidos:
        print(f"{len(fallidos)} ESCENARIO(S) CON FALLOS:")
        for f in fallidos:
            print(f"  - {f}")
        raise SystemExit(1)
    print(f"{titulo_suite}: TODO SE CUMPLE")
    raise SystemExit(0)
