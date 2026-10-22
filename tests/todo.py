"""Corre TODAS las suites de pruebas, una tras otra, y resume el resultado.

    venv\\Scripts\\python tests\\todo.py              # todo
    venv\\Scripts\\python tests\\todo.py --rapido     # sin las mas lentas (rendimiento, interfaz, respaldos)
    venv\\Scripts\\python tests\\todo.py inventario caja   # solo esas

Cada suite usa carpetas temporales (DM_DATA_DIR): nunca toca la base de datos real.
Termina con codigo 0 solo si TODAS pasan.
"""
from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001
    pass

AQUI = Path(__file__).resolve().parent

# (nombre del archivo, que verifica, es lenta)
SUITES = [
    ("contrato", "reglas numericas del negocio (presentaciones, fiado, abonos, mora, numeracion)", False),
    ("validacion", "entradas invalidas y limites", False),
    ("transacciones", "fallos a mitad de una operacion", False),
    ("migraciones", "actualizar bases de versiones anteriores", False),
    ("respaldos", "copias de seguridad y restauracion", True),
    ("inventario", "productos, alertas y autocompletado externo", False),
    ("devoluciones", "anulaciones y devoluciones", False),
    ("coherencia", "la misma cifra por todos los caminos", False),
    ("documentos", "texto y datos de lo que se imprime", False),
    ("caja", "libreta y conciliacion", False),
    ("dinero", "decimales, redondeos y conservacion", False),
    ("semilla", "inventario inicial", False),
    ("seguridad", "privacidad y entradas hostiles", False),
    ("rendimiento", "volumen de datos", True),
    ("actualizador", "reemplazar el programa sin perder nada", False),
    ("interfaz", "pantallas y dialogos en modo offscreen", True),
    ("funcional", "un dia de trabajo manejando solo la interfaz", True),
]


def main(argv: list[str]) -> int:
    rapido = "--rapido" in argv
    elegidas = [a for a in argv if not a.startswith("--")]
    suites = [s for s in SUITES if (not elegidas or s[0] in elegidas) and not (rapido and s[2])]
    desconocidas = [a for a in elegidas if a not in {s[0] for s in SUITES}]
    if desconocidas:
        print("Suites desconocidas:", ", ".join(desconocidas), "\nLas que hay:", ", ".join(s[0] for s in SUITES))
        return 2

    resultados = []
    inicio = time.time()
    for nombre, _que, _lenta in suites:
        t0 = time.time()
        res = subprocess.run([sys.executable, str(AQUI / f"{nombre}.py")], capture_output=True,
                             text=True, encoding="utf-8", errors="replace")
        salida = res.stdout + res.stderr
        ok = res.returncode == 0
        verificaciones = salida.count("  ok  ")
        fallas = salida.count(" FALLA ")
        resultados.append((nombre, ok, verificaciones, fallas, time.time() - t0))
        print(f"{'ok   ' if ok else 'FALLA'}  {nombre:<14} {verificaciones:>4} verificaciones  {fallas:>3} fallas  {time.time() - t0:6.1f} s", flush=True)
        if not ok:
            print("\n".join("      " + linea for linea in salida.splitlines()
                            if " FALLA " in linea or "Traceback" in linea or "Error" in linea)[:6000])

    print("-" * 66)
    total = sum(r[2] for r in resultados)
    malas = [r[0] for r in resultados if not r[1]]
    print(f"{len(resultados)} suites, {total} verificaciones, {time.time() - inicio:.0f} s")
    if malas:
        print("CON FALLOS:", ", ".join(malas))
        return 1
    print("TODO SE CUMPLE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
