"""Copias de seguridad y restauracion: nunca se pierde lo que habia.

    venv\\Scripts\\python tests\\respaldos.py

Todo ocurre en una carpeta temporal (DM_DATA_DIR): la base real y las copias reales
del usuario no se tocan. Se prueban archivos corruptos y truncados, bases de
versiones anteriores, fallos a mitad de la copia, archivos bloqueados, rutas con
'..', disco lleno y la rotacion de las copias automaticas.
"""
from __future__ import annotations

import os
import shutil
import sqlite3
import time
from pathlib import Path

import _arnes as arnes
from _arnes import arrancar_base, revisar
from migraciones import DATOS_STITH, FIXTURES, _volcado


def _carpeta() -> Path:
    return Path(os.environ["DM_DATA_DIR"])


def _preparar():
    """Base con un producto y un cliente. Devuelve (BackupController, ProductoController)."""
    arrancar_base()
    from controllers.backup_controller import BackupController
    from controllers.cliente_controller import ClienteController
    from controllers.producto_controller import ProductoController

    pc = ProductoController()
    pc.crear("A", "Arroz", 3800, 10, "libra", 5, None, None, [])
    ClienteController().crear({"nombre": "Ana", "telefono": "300"})
    return BackupController(), pc


def _db() -> Path:
    from config import DB_PATH
    return Path(DB_PATH)


def _copias() -> Path:
    from config import BACKUPS_DIR
    return Path(BACKUPS_DIR)


def _productos() -> list[str]:
    from controllers.producto_controller import ProductoController
    return [p["nombre"] for p in ProductoController().listar_dict()]


def _archivos_de_datos() -> set[str]:
    """Lo que hay en la carpeta de datos, sin las copias de seguridad."""
    return {f.name for f in _carpeta().iterdir() if f.is_file()}


# ============================================================ B1
def escenario_b1():
    """Restaurar una copia buena: vuelve ese estado y antes se guarda el actual."""
    bc, pc = _preparar()
    n1 = bc.crear("manual")["nombre"]
    pc.crear("B", "Frijol", 5000, 5, "libra", 5, None, None, [])
    antes = _volcado(_db())
    revisar(sorted(_productos()) == ["Arroz", "Frijol"], "antes de restaurar hay 2 productos")

    r = bc.restaurar(n1)
    revisar(r.get("ok"), f"la restauracion termina ({r.get('error', '')})")
    revisar(_productos() == ["Arroz"], f"quedan los datos de la copia ({_productos()})")

    previa = _copias() / r["copia_previa"]
    revisar(previa.exists() and "previa" in r["copia_previa"], "se guardo una copia previa del estado de antes")
    revisar(_volcado(previa) == antes, "la copia previa contiene exactamente lo que habia antes de restaurar")
    from controllers.inventario_controller import InventarioController
    revisar(InventarioController().verificar_cuadre() == [], "el inventario restaurado cuadra")
    from database.db import verificar_integridad
    revisar(verificar_integridad() == {"integridad": [], "referencias_rotas": []}, "la base restaurada esta sana")


# ============================================================ B2
def escenario_b2():
    """Copias corruptas, truncadas o ajenas se rechazan y la base activa no se toca."""
    bc, pc = _preparar()
    buena = bc.crear("manual")["nombre"]
    original = (_copias() / buena).read_bytes()
    antes = _volcado(_db())

    candidatos = {}
    candidatos["texto que no es una base"] = b"esto no es una base de datos " * 50
    candidatos["archivo vacio"] = b""
    candidatos["base valida truncada a la mitad"] = original[: len(original) // 2]
    # Una pagina del medio pisada: las tablas se ven, pero la base esta danada.
    danada = bytearray(original)
    inicio = (len(danada) // 4096 // 2) * 4096
    danada[inicio:inicio + 4096] = b"\xff" * 4096
    candidatos["base con una pagina danada"] = bytes(danada)

    ajena = _carpeta() / "ajena.db"
    con = sqlite3.connect(ajena)
    con.execute("CREATE TABLE cosas (x INTEGER)")
    con.commit()
    con.close()
    candidatos["base de otro programa"] = ajena.read_bytes()

    for i, (nombre, contenido) in enumerate(candidatos.items()):
        archivo = _copias() / f"dm_manual_2026-01-0{i + 1}_000000.db"
        archivo.write_bytes(contenido)
        r = bc.restaurar(archivo.name)
        revisar(r.get("ok") is False and bool(r.get("error")), f"restaurar «{nombre}» se rechaza con mensaje")
        revisar(_volcado(_db()) == antes, f"restaurar «{nombre}»: la base activa queda intacta")
    revisar(not any("previa" in f.name for f in _copias().iterdir()),
            "al rechazar una copia mala no se genera ninguna copia previa inutil")
    revisar(_productos() == ["Arroz"], "y la aplicacion sigue funcionando con sus datos")


# ============================================================ B3
def escenario_b3():
    """Restaurar una copia de una VERSION ANTERIOR deja la aplicacion usable sin reiniciar."""
    bc, pc = _preparar()
    vieja = _copias() / "dm_manual_2026-09-01_100000.db"
    con = sqlite3.connect(vieja)
    con.executescript((FIXTURES / "esquema_stith.sql").read_text(encoding="utf-8"))
    con.executescript(DATOS_STITH)
    con.commit()
    con.close()

    r = bc.restaurar(vieja.name)
    revisar(r.get("ok"), f"la copia vieja se restaura ({r.get('error', '')})")

    # La pantalla le pide al usuario reiniciar, pero hasta que lo haga la aplicacion
    # sigue abierta sobre la base restaurada: tiene que funcionar ya.
    from controllers.cliente_controller import ClienteController
    from controllers.deuda_controller import DeudaController
    try:
        clientes = ClienteController().listar()
        revisar(len(clientes) == 2, f"se listan los 2 clientes de la copia vieja sin reiniciar ({len(clientes)})")
        revisar(len(DeudaController().listar_deudores()) == 1, "y la cartera funciona")
    except Exception as e:  # noqa: BLE001
        revisar(False, f"la base vieja restaurada se usa sin reiniciar [{type(e).__name__}: {str(e)[:80]}]")


# ============================================================ B4
def escenario_b4():
    """La copia falla a mitad de la restauracion: la base activa no queda a medias."""
    bc, pc = _preparar()
    n1 = bc.crear("manual")["nombre"]
    pc.crear("B", "Frijol", 5000, 5, "libra", 5, None, None, [])
    antes = _volcado(_db())
    archivos_antes = _archivos_de_datos()

    import controllers.backup_controller as bcm

    real = bcm._copiar_base
    llamadas = {"n": 0}

    def _copia_que_se_corta(origen, destino):
        llamadas["n"] += 1
        if llamadas["n"] == 1:        # la copia previa se hace bien
            return real(origen, destino)
        Path(destino).write_bytes(b"SQLite format 3\x00" + b"\x00" * 100)   # media pagina de basura
        raise sqlite3.OperationalError("disk I/O error (inyectado)")

    bcm._copiar_base = _copia_que_se_corta
    try:
        r = bc.restaurar(n1)
    finally:
        bcm._copiar_base = real
    revisar(r.get("ok") is False and bool(r.get("error")), f"el fallo se informa ({r.get('error', '')[:60]})")
    revisar(_volcado(_db()) == antes, "la base activa queda EXACTAMENTE como estaba")
    revisar(sorted(_productos()) == ["Arroz", "Frijol"], "y la aplicacion sigue con sus datos")
    revisar(_archivos_de_datos() == archivos_antes, f"no quedan archivos temporales sueltos ({_archivos_de_datos() - archivos_antes})")


# ============================================================ B5
def escenario_b5():
    """Una base bloqueada por otro programa: error claro, nada se pierde."""
    bc, pc = _preparar()
    n1 = bc.crear("manual")["nombre"]
    pc.crear("B", "Frijol", 5000, 5, "libra", 5, None, None, [])
    antes = _volcado(_db())

    import controllers.backup_controller as bcm
    bcm.ESPERA_MAXIMA_SEGUNDOS = 1          # en uso real son 15; aqui no hace falta esperar tanto

    bloqueo = sqlite3.connect(_db(), timeout=0.1)
    bloqueo.execute("BEGIN EXCLUSIVE")
    try:
        t0 = time.time()
        try:
            r = bc.restaurar(n1)
        except Exception as e:  # noqa: BLE001
            r = {"ok": False, "excepcion": f"{type(e).__name__}: {str(e)[:70]}"}
        revisar(r.get("ok") is False and bool(r.get("error")) and not r.get("excepcion"),
                f"con la base bloqueada se informa con un mensaje, sin excepcion ({r})")
        revisar(time.time() - t0 < 60, "y no se queda esperando para siempre")
    finally:
        bloqueo.rollback()
        bloqueo.close()
    revisar(_volcado(_db()) == antes, "al soltarse el bloqueo la base sigue exactamente igual")
    revisar(bc.restaurar(n1).get("ok"), "y ahora la restauracion si funciona")


# ============================================================ B6
def escenario_b6():
    """Crear, importar y exportar copias cuando el disco falla."""
    bc, pc = _preparar()
    import controllers.backup_controller as bcm

    # --- crear: un fallo no deja un archivo a medias que parezca una copia
    antes = {f.name for f in _copias().iterdir()}
    real = bcm._copiar_base

    def _disco_lleno(origen, destino):
        Path(destino).write_bytes(b"")              # lo que deja sqlite al abrir el destino
        raise OSError(28, "No space left on device")

    bcm._copiar_base = _disco_lleno
    try:
        r = bc.crear("manual")
    finally:
        bcm._copiar_base = real
    revisar(r.get("ok") is False and bool(r.get("error")), "crear con disco lleno se informa")
    nuevos = {f.name for f in _copias().iterdir()} - antes
    revisar(not nuevos, f"y no deja un archivo fantasma en la lista de copias ({nuevos})")

    # --- exportar / importar: disco lleno
    n1 = bc.crear("manual")["nombre"]
    real_copy = shutil.copy2

    def _copy_falla(*a, **k):
        raise OSError(28, "No space left on device")

    shutil.copy2 = _copy_falla
    try:
        revisar(bc.exportar(n1, str(_carpeta() / "salida.db")).get("ok") is False, "exportar con disco lleno se informa")
        externo = _carpeta() / "externo.db"
        shutil.copyfile(_copias() / n1, externo)
        revisar(bc.importar(str(externo)).get("ok") is False, "importar con disco lleno se informa")
    finally:
        shutil.copy2 = real_copy
    revisar(not (_carpeta() / "salida.db").exists(), "exportar fallido no deja un archivo de salida a medias")
    revisar(not any("importada" in f.name for f in _copias().iterdir()), "importar fallido no deja una copia importada a medias")

    # --- carpeta de copias que no se puede usar
    revisar(bc.exportar(n1, str(_carpeta() / "no_existe" / "x.db")).get("ok") is False,
            "exportar a una carpeta que no existe se informa")


# ============================================================ B7
def escenario_b7():
    """Importar solo acepta bases de DM, sin pisar nada y con nombres unicos."""
    bc, pc = _preparar()
    n1 = bc.crear("manual")["nombre"]
    valida = _carpeta() / "valida.db"
    shutil.copyfile(_copias() / n1, valida)

    ajena = _carpeta() / "ajena.db"
    con = sqlite3.connect(ajena)
    con.execute("CREATE TABLE cosas (x INTEGER)")
    con.commit()
    con.close()
    basura = _carpeta() / "basura.db"
    basura.write_bytes(b"nada que ver" * 100)
    truncada = _carpeta() / "truncada.db"
    truncada.write_bytes(valida.read_bytes()[:3000])

    for nombre, ruta in (("una base de otro programa", ajena), ("un archivo de texto", basura),
                         ("una base truncada", truncada), ("un archivo que no existe", _carpeta() / "nada.db")):
        r = bc.importar(str(ruta))
        revisar(r.get("ok") is False and bool(r.get("error")), f"importar {nombre} se rechaza")

    a = bc.importar(str(valida))
    b = bc.importar(str(valida))
    revisar(a.get("ok") and b.get("ok") and a["nombre"] != b["nombre"],
            f"dos importaciones seguidas no se pisan ({a.get('nombre')} / {b.get('nombre')})")
    revisar(sum("importada" in c["tipo"] for c in bc.listar()) == 2, "las dos aparecen en la lista")


# ============================================================ B8
def escenario_b8():
    """Los nombres de copia no pueden apuntar fuera de la carpeta de copias."""
    bc, pc = _preparar()
    fuera = _carpeta() / "fuera.db"
    fuera.write_bytes(b"importante, no se debe borrar")
    antes = _volcado(_db())
    nombres = ["..\\fuera.db", "../fuera.db", str(fuera), "subcarpeta\\x.db", ""]

    for nombre in nombres:
        for operacion, llamada in (("eliminar", lambda n: bc.eliminar(n)),
                                   ("restaurar", lambda n: bc.restaurar(n)),
                                   ("exportar", lambda n: bc.exportar(n, str(_carpeta() / "copia_robada.db")))):
            try:
                r = llamada(nombre)
            except Exception as e:  # noqa: BLE001
                r = {"ok": False, "excepcion": str(e)}
            revisar(r.get("ok") is False, f"{operacion}({nombre!r}) se rechaza")
    revisar(fuera.exists() and fuera.read_bytes() == b"importante, no se debe borrar",
            "el archivo de fuera de la carpeta de copias sigue intacto")
    revisar(not (_carpeta() / "copia_robada.db").exists(), "y no se copio nada de fuera")
    revisar(_volcado(_db()) == antes, "la base activa no cambio")


# ============================================================ B9
def escenario_b9():
    """Rotacion: solo las automaticas viejas se borran; las manuales y previas, nunca."""
    bc, pc = _preparar()
    base = bc.crear("manual")["nombre"]
    for dia in range(1, 18):                         # 17 automaticas
        shutil.copyfile(_copias() / base, _copias() / f"dm_auto_2026-02-{dia:02d}_080000.db")
    shutil.copyfile(_copias() / base, _copias() / "dm_previa_2026-01-01_080000.db")
    shutil.copyfile(_copias() / base, _copias() / "dm_importada_2026-01-02_080000.db")

    r = bc.crear("auto")
    revisar(r.get("ok"), "se crea la automatica de hoy")
    c = bc.listar()
    autos = [x for x in c if x["tipo"] == "auto"]
    revisar(len(autos) == 15, f"quedan 15 automaticas (hay {len(autos)})")
    revisar(any(x["nombre"] == r["nombre"] for x in autos), "la recien creada se conserva")
    revisar(not any(x["nombre"].startswith("dm_auto_2026-02-01") for x in autos), "las mas viejas son las que se borran")
    revisar(sum(x["tipo"] == "manual" for x in c) == 1, "la manual no se toca")
    revisar(sum(x["tipo"] == "previa" for x in c) == 1, "la previa no se toca")
    revisar(sum(x["tipo"] == "importada" for x in c) == 1, "la importada no se toca")
    revisar(bc.crear_automatica_del_dia().get("omitida") is True, "ya hay automatica de hoy: no se crea otra")

    # Un archivo de nombre raro o ilegible no tumba la lista.
    (_copias() / "dm_cualquier_cosa.db").write_bytes(b"x")
    (_copias() / "dm_manual_fecha-rara_xx.db").write_bytes(b"x")
    try:
        revisar(len(bc.listar()) >= 20, "archivos con nombre raro no rompen el listado")
    except Exception as e:  # noqa: BLE001
        revisar(False, f"archivos con nombre raro no rompen el listado [{type(e).__name__}]")


# ============================================================ B10
def escenario_b10():
    """Borrar datos: si la copia obligatoria falla, no se borra NADA."""
    bc, pc = _preparar()
    antes = _volcado(_db())

    destinos = {
        "una carpeta imposible": str(_db() / "dentro" / "x.db"),     # dm.db es un archivo, no una carpeta
        "un texto vacio": "   ",
    }
    for nombre, ruta in destinos.items():
        for operacion in (bc.borrar_todo, bc.limpiar_manteniendo_productos):
            try:
                r = operacion(ruta)
            except Exception as e:  # noqa: BLE001
                r = {"ok": False, "excepcion": str(e)[:60]}
            revisar(r.get("ok") is False and bool(r.get("error")) and not r.get("excepcion"),
                    f"{operacion.__name__} con destino «{nombre}» se rechaza con mensaje ({r.get('error', r.get('excepcion', ''))[:50]})")
            revisar(_volcado(_db()) == antes, f"{operacion.__name__} con destino «{nombre}»: no se borro nada")

    # Y con un destino bueno si funciona, y la copia exportada tiene todo.
    destino = _carpeta() / "salida" / "todo.db"
    r = bc.borrar_todo(str(destino))
    revisar(r.get("ok"), f"con un destino valido se borra ({r.get('error', '')})")
    revisar(_volcado(destino) == antes, "la copia exportada contiene todo lo que se borro")
    revisar(_productos() == [], "y la base queda vacia")
    from controllers.inventario_controller import InventarioController
    revisar(InventarioController().verificar_cuadre() == [], "vacia y sin descuadres")


# ============================================================ B11
def escenario_b11():
    """La copia obligatoria no puede guardarse encima de la base en uso."""
    bc, pc = _preparar()
    antes = _volcado(_db())
    t0 = time.time()
    for operacion in (bc.borrar_todo, bc.limpiar_manteniendo_productos):
        try:
            r = operacion(str(_db()))
        except Exception as e:  # noqa: BLE001
            r = {"ok": False, "excepcion": str(e)[:60]}
        revisar(r.get("ok") is False and "encima" in r.get("error", ""),
                f"{operacion.__name__}: se rechaza diciendo que no puede ir encima de la base ({r.get('error', r.get('excepcion', ''))[:70]})")
    revisar(time.time() - t0 < 5, "y responde de inmediato, sin esperar ni intentar la copia")
    revisar(_volcado(_db()) == antes, "no se borro nada")


# ============================================================ B12
def escenario_b12():
    """Borrar todo funciona aunque la base traiga una tabla con comillas en el nombre."""
    bc, pc = _preparar()
    con = sqlite3.connect(_db())
    con.execute('CREATE TABLE "extra""rara" (x INTEGER)')
    con.execute('INSERT INTO "extra""rara" VALUES (1), (2)')
    con.commit()
    con.close()
    destino = _carpeta() / "salida" / "todo.db"
    r = bc.borrar_todo(str(destino))
    revisar(r.get("ok"), f"el borrado termina ({r.get('error', '')})")
    con = sqlite3.connect(_db())
    n = con.execute('SELECT COUNT(*) FROM "extra""rara"').fetchone()[0]
    con.close()
    revisar(n == 0, "la tabla con comillas en el nombre queda vacia")
    revisar(_productos() == [], "y los productos tambien")


# ============================================================ B13
def escenario_b13():
    """Los restos de una copia interrumpida se limpian al abrir y nunca figuran como copias."""
    bc, pc = _preparar()
    resto_copias = _copias() / "dm_manual_2026-01-01_000000.db.parcial"
    resto_base = _db().with_name(_db().name + ".parcial")
    resto_copias.write_bytes(b"copia a medias")
    resto_base.write_bytes(b"restauracion a medias")
    revisar(all("parcial" not in c["nombre"] for c in bc.listar()), "un .parcial nunca aparece en la lista de copias")

    from controllers.backup_controller import BackupController

    BackupController()
    revisar(not resto_copias.exists() and not resto_base.exists(), "al abrir se borran los restos de copias y restauraciones interrumpidas")
    revisar(_productos() == ["Arroz"], "y la base no se toco")


# ============================================================ B14
def escenario_b14():
    """La carpeta de copias no se puede usar (es un archivo, no una carpeta): se informa, sin excepciones."""
    bc, pc = _preparar()
    import controllers.backup_controller as bcm

    carpeta = _copias()
    shutil.rmtree(carpeta)
    carpeta.write_bytes(b"soy un archivo, no una carpeta")       # lo que impide crear copias ahi
    try:
        for nombre, llamada in (("crear", lambda: bc.crear("manual")),
                                ("crear automatica", lambda: bc.crear_automatica_del_dia()),
                                ("importar", lambda: bc.importar(str(_db())))):
            try:
                r = llamada()
                revisar(isinstance(r, dict) and r.get("ok") is False and bool(r.get("error")),
                        f"{nombre}: devuelve un error con mensaje, sin excepcion ({str(r)[:80]})")
            except Exception as e:  # noqa: BLE001
                revisar(False, f"{nombre}: NO debe lanzar excepcion [{type(e).__name__}: {str(e)[:70]}]")
        for nombre, llamada in (("listar", lambda: bc.listar()), ("resumen", lambda: bc.resumen()),
                                ("abrir un controlador nuevo", lambda: bcm.BackupController())):
            try:
                llamada()
                revisar(True, f"{nombre}: sin excepcion")
            except Exception as e:  # noqa: BLE001
                revisar(False, f"{nombre}: NO debe lanzar excepcion [{type(e).__name__}: {str(e)[:70]}]")
        revisar(bc.listar() == [], "sin carpeta de copias la lista sale vacia")
        revisar(_productos() == ["Arroz"], "y la base en uso no se toco")
    finally:
        carpeta.unlink()
        carpeta.mkdir()


ESCENARIOS = {
    "b1": ("B1  Restaurar una copia buena", escenario_b1),
    "b2": ("B2  Restaurar copias corruptas o ajenas", escenario_b2),
    "b3": ("B3  Restaurar una copia de version anterior", escenario_b3),
    "b4": ("B4  Fallo a mitad de la restauracion", escenario_b4),
    "b5": ("B5  Base bloqueada durante la restauracion", escenario_b5),
    "b6": ("B6  Disco lleno al crear, exportar e importar", escenario_b6),
    "b7": ("B7  Importar copias invalidas y repetidas", escenario_b7),
    "b8": ("B8  Nombres de copia con rutas peligrosas", escenario_b8),
    "b9": ("B9  Rotacion de copias automaticas", escenario_b9),
    "b10": ("B10 Borrado de datos con destino invalido", escenario_b10),
    "b11": ("B11 Copia de borrado encima de la base en uso", escenario_b11),
    "b12": ("B12 Borrar todo con un nombre de tabla con comillas", escenario_b12),
    "b13": ("B13 Restos de una copia interrumpida", escenario_b13),
    "b14": ("B14 Carpeta de copias inutilizable", escenario_b14),
}

if __name__ == "__main__":
    arnes.ejecutar(__file__, ESCENARIOS, "RESPALDOS - copias de seguridad y restauracion")
