"""El actualizador: reemplaza el programa sin dejarlo inservible ni tocar los datos.

    venv\\Scripts\\python tests\\actualizador.py

Se prueba sobre una "instalacion" de mentira en una carpeta temporal: nunca se toca
una instalacion real, ni se cierra un DM abierto (las funciones que hacen eso se
sustituyen). Cubre el reemplazo, el fallo a mitad de la copia, un archivo bloqueado,
un paquete danado y la conservacion de los archivos y datos que no son del programa.
"""
from __future__ import annotations

import hashlib
import os
import shutil
import sys
from pathlib import Path

import _arnes as arnes
from _arnes import revisar

sys.path.insert(0, str(arnes.RAIZ / "actualizador"))


def _arbol(raiz: Path) -> dict[str, str]:
    """ruta relativa -> hash del contenido, de todo lo que hay bajo `raiz`."""
    salida = {}
    for f in sorted(raiz.rglob("*")):
        if f.is_file():
            salida[str(f.relative_to(raiz))] = hashlib.sha256(f.read_bytes()).hexdigest()
    return salida


def _escribir(base: Path, archivos: dict[str, str]) -> None:
    for ruta, contenido in archivos.items():
        destino = base / ruta
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(contenido, encoding="utf-8")


def _escenario():
    """(paquete nuevo, instalacion vieja, carpeta de datos del usuario)."""
    raiz = Path(os.environ["DM_DATA_DIR"])
    nuevo, viejo, datos = raiz / "paquete" / "DM_nuevo", raiz / "Program Files" / "DM", raiz / "AppData" / "DM"
    _escribir(nuevo, {
        "DM.exe": "exe version 1.3.0",
        "_internal/base_library.zip": "zip nuevo",
        "_internal/PySide6/Qt6Core.dll": "qt nuevo",
        "_internal/assets/factura/factura.html": "plantilla nueva",
        "_internal/modulo_nuevo.pyd": "solo existe en la version nueva",
    })
    _escribir(viejo, {
        "DM.exe": "exe version 1.2.0",
        "_internal/base_library.zip": "zip viejo",
        "_internal/PySide6/Qt6Core.dll": "qt viejo",
        "_internal/modulo_viejo.pyd": "ya no existe en la version nueva",
        "unins000.exe": "desinstalador de Inno Setup",
        "unins000.dat": "datos del desinstalador",
    })
    _escribir(datos, {"dm.db": "BASE DE DATOS DEL USUARIO", "registro.log": "log"})
    return nuevo, viejo, datos


# ============================================================ U1
def escenario_u1():
    """Una actualizacion normal: archivos nuevos, sin sobrantes viejos, sin tocar lo ajeno."""
    import actualizar

    nuevo, viejo, datos = _escenario()
    datos_antes = _arbol(datos)
    ajenos_antes = {k: v for k, v in _arbol(viejo).items() if k.startswith("unins")}

    actualizar.aplicar_actualizacion(nuevo, viejo)

    despues = _arbol(viejo)
    revisar((viejo / "DM.exe").read_text() == "exe version 1.3.0", "DM.exe es el nuevo")
    revisar((viejo / "_internal/PySide6/Qt6Core.dll").read_text() == "qt nuevo", "las librerias son las nuevas")
    revisar((viejo / "_internal/modulo_nuevo.pyd").exists(), "llegan los archivos que solo trae la version nueva")
    revisar(not (viejo / "_internal/modulo_viejo.pyd").exists(), "no quedan archivos viejos que la version nueva ya no trae")
    revisar({k: v for k, v in despues.items() if k.startswith("unins")} == ajenos_antes,
            "el desinstalador de Inno Setup (que no es del paquete) no se toca")
    revisar(_arbol(datos) == datos_antes, "la base de datos y el registro del usuario quedan intactos")
    sobrantes = [p.name for p in viejo.iterdir() if "respaldo" in p.name.lower() or p.name.endswith(".parcial")]
    revisar(not sobrantes, f"no quedan carpetas de respaldo temporales ({sobrantes})")


# ============================================================ U2
def escenario_u2():
    """Un fallo a mitad de la copia: la instalacion queda EXACTAMENTE como estaba."""
    import actualizar

    nuevo, viejo, datos = _escenario()
    antes_viejo, antes_datos = _arbol(viejo), _arbol(datos)

    real_copytree, real_copy2 = shutil.copytree, shutil.copy2
    llamadas = {"n": 0}

    def _copytree_que_se_corta(origen, destino, *a, **k):
        # copia la mitad de la carpeta y se cae, como un disco lleno
        Path(destino).mkdir(parents=True, exist_ok=True)
        (Path(destino) / "a_medias.dll").write_text("copia incompleta")
        raise OSError(28, "No space left on device (inyectado)")

    shutil.copytree = _copytree_que_se_corta
    try:
        try:
            actualizar.aplicar_actualizacion(nuevo, viejo)
            revisar(False, "la actualizacion debia fallar")
        except OSError:
            revisar(True, "el fallo se informa (OSError)")
    finally:
        shutil.copytree, shutil.copy2 = real_copytree, real_copy2

    revisar(_arbol(viejo) == antes_viejo, "la instalacion vieja queda byte por byte como estaba")
    revisar(_arbol(datos) == antes_datos, "los datos del usuario no se tocaron")
    revisar((viejo / "DM.exe").read_text() == "exe version 1.2.0", "el programa viejo sigue siendo ejecutable")

    # y se puede reintentar despues
    actualizar.aplicar_actualizacion(nuevo, viejo)
    revisar((viejo / "DM.exe").read_text() == "exe version 1.3.0", "reintentar despues funciona")


# ============================================================ U3
def escenario_u3():
    """Un archivo de la instalacion queda bloqueado: no se pierde nada."""
    import actualizar

    nuevo, viejo, datos = _escenario()
    antes_viejo = _arbol(viejo)

    # En Windows un archivo abierto impide mover/borrar la carpeta que lo contiene.
    bloqueado = open(viejo / "_internal/PySide6/Qt6Core.dll", "rb")
    try:
        try:
            actualizar.aplicar_actualizacion(nuevo, viejo)
            revisar(False, "con un archivo bloqueado la actualizacion debia fallar")
        except OSError:
            revisar(True, "el bloqueo se informa como OSError (el mensaje sale en pantalla)")
    finally:
        bloqueado.close()
    revisar(_arbol(viejo) == antes_viejo, "la instalacion queda intacta pese al bloqueo")
    actualizar.aplicar_actualizacion(nuevo, viejo)
    revisar((viejo / "DM.exe").read_text() == "exe version 1.3.0", "al soltar el archivo, actualizar funciona")


# ============================================================ U4
def escenario_u4():
    """main(): paquete danado, sin instalacion, exito y fallo; nunca cierra un DM real."""
    import actualizar

    nuevo, viejo, datos = _escenario()
    mensajes: list[tuple[str, bool]] = []
    lanzado: list = []

    actualizar._avisar = lambda texto, *, es_error=False: mensajes.append((texto, es_error))
    actualizar._cerrar_dm = lambda: lanzado.append("cerrar")           # NO mata ningun DM real
    actualizar.subprocess.Popen = lambda cmd, *a, **k: lanzado.append(("abrir", cmd[0]))

    # paquete danado: sin DM.exe
    paquete_malo = nuevo.parent / "malo"
    paquete_malo.mkdir()
    actualizar._carpeta_de_origen = lambda: paquete_malo
    actualizar._ruta_instalada = lambda: viejo
    antes = _arbol(viejo)
    revisar(actualizar.main() == 1 and mensajes[-1][1], "un paquete sin DM.exe se rechaza con un aviso de error")
    revisar(_arbol(viejo) == antes and "cerrar" not in lanzado,
            "y ni siquiera se cierra DM ni se toca la instalacion")

    # sin instalacion
    actualizar._carpeta_de_origen = lambda: nuevo
    actualizar._ruta_instalada = lambda: None
    lanzado.clear()
    revisar(actualizar.main() == 1 and "cerrar" not in lanzado, "sin DM instalado se avisa y no se cierra nada")

    # exito
    actualizar._ruta_instalada = lambda: viejo
    mensajes.clear()
    lanzado.clear()
    revisar(actualizar.main() == 0, "una actualizacion normal termina bien")
    revisar(lanzado[0] == "cerrar" and lanzado[1][0] == "abrir" and str(viejo) in lanzado[1][1],
            f"cierra DM, actualiza y vuelve a abrir el DM actualizado ({lanzado})")

    # fallo: el mensaje dice que la instalacion sigue como estaba
    nuevo2, viejo2, _ = nuevo, viejo, None
    _escribir(viejo2, {"DM.exe": "exe version 1.2.0", "_internal/x.dll": "viejo"})
    antes = _arbol(viejo2)
    real = shutil.copytree
    shutil.copytree = lambda *a, **k: (_ for _ in ()).throw(OSError(5, "Acceso denegado (inyectado)"))
    try:
        mensajes.clear()
        lanzado.clear()
        revisar(actualizar.main() == 1, "si la copia falla, main() devuelve error")
    finally:
        shutil.copytree = real
    revisar(_arbol(viejo2) == antes, "y la instalacion queda como estaba")
    revisar(mensajes and mensajes[-1][1] and "como estaba" in mensajes[-1][0].lower(),
            f"el mensaje explica que el programa sigue como estaba ({mensajes[-1][0][:80] if mensajes else ''})")
    revisar(any(isinstance(x, tuple) and x[0] == "abrir" for x in lanzado),
            "tras un fallo se vuelve a abrir el DM que seguia instalado")


ESCENARIOS = {
    "u1": ("U1  Actualizacion normal", escenario_u1),
    "u2": ("U2  Fallo a mitad de la copia", escenario_u2),
    "u3": ("U3  Archivo bloqueado", escenario_u3),
    "u4": ("U4  main(): paquete danado, sin instalacion, exito y fallo", escenario_u4),
}

if __name__ == "__main__":
    arnes.ejecutar(__file__, ESCENARIOS, "ACTUALIZADOR - reemplazar el programa sin perder nada")
