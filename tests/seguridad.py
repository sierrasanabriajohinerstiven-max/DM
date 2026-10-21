"""Seguridad y privacidad de lo que DM guarda y escribe en disco.

    venv\\Scripts\\python tests\\seguridad.py

DM es local y de un solo usuario, asi que aqui no hay autenticacion que probar: lo que se
comprueba es que los textos raros no rompan nada ni se interpreten como instrucciones,
que no queden datos de clientes tirados en disco y que los errores no los repitan.
"""
from __future__ import annotations

import os
import tempfile
import time
from pathlib import Path

import _arnes as arnes
from _arnes import arrancar_base, revisar


# ============================================================ X1
def escenario_x1():
    """Los PDF temporales viven en una carpeta privada con nombres seguros y se borran."""
    from utils import temporales

    carpeta = temporales.carpeta()
    revisar(carpeta.exists() and carpeta.name.startswith("DM_privado_"), f"hay una carpeta privada propia ({carpeta.name})")
    revisar(temporales.carpeta() == carpeta, "y es la misma durante toda la ejecucion")

    for nombre in ("DM_Factura_0001", "../../Windows/system32/x", "a/b\\c:d*?<>|e", "", "   ", "ñandú café", "x" * 500):
        ruta = Path(temporales.ruta_pdf(nombre))
        revisar(ruta.parent == carpeta and ruta.suffix == ".pdf" and len(ruta.name) <= 90 and ".." not in ruta.name
                and not any(ch in ruta.name for ch in '/\\:*?<>|"'),
                f"el nombre {nombre[:25]!r} se convierte en un archivo seguro dentro de la carpeta ({ruta.name[:40]})")

    archivo = Path(temporales.ruta_pdf("prueba"))
    archivo.write_bytes(b"%PDF datos del cliente")
    temporales.limpiar()
    revisar(not archivo.exists() and not carpeta.exists(), "al limpiar se borra la carpeta con todo lo que tenia")
    revisar(temporales.carpeta().exists() and temporales.carpeta() != carpeta, "y se puede volver a usar (carpeta nueva)")
    temporales.limpiar()


# ============================================================ X2
def escenario_x2():
    """Se barren los PDF que dejaron versiones anteriores, y solo esos."""
    from utils import temporales

    falsa = Path(os.environ["DM_DATA_DIR"]) / "TEMP"
    falsa.mkdir()
    real = tempfile.gettempdir
    tempfile.gettempdir = lambda: str(falsa)
    try:
        viejo = falsa / "DM_Factura_0001.pdf"
        reciente = falsa / "DM_Factura_0002.pdf"
        ajeno = falsa / "informe.pdf"
        otro_dm = falsa / "DM_notas.txt"
        for f in (viejo, reciente, ajeno, otro_dm):
            f.write_bytes(b"x")
        hace_dos_horas = time.time() - 7200
        os.utime(viejo, (hace_dos_horas, hace_dos_horas))
        os.utime(ajeno, (hace_dos_horas, hace_dos_horas))
        os.utime(otro_dm, (hace_dos_horas, hace_dos_horas))

        n = temporales.barrer_restos_antiguos()
        revisar(n == 1 and not viejo.exists(), f"se borra el DM_*.pdf viejo ({n})")
        revisar(reciente.exists(), "no se toca uno de hace un momento (puede estar en uso)")
        revisar(ajeno.exists() and otro_dm.exists(), "ni archivos que no son PDF de DM")
        revisar(temporales.barrer_restos_antiguos() == 0, "y repetir no borra nada mas")
    finally:
        tempfile.gettempdir = real


ESCENARIOS = {
    "x1": ("X1  PDF temporales en carpeta privada", escenario_x1),
    "x2": ("X2  Barrido de PDF de versiones anteriores", escenario_x2),
}

if __name__ == "__main__":
    arnes.ejecutar(__file__, ESCENARIOS, "SEGURIDAD - privacidad y entradas hostiles")
