"""Copias de seguridad de la base de datos.

Las copias se hacen con la API de respaldo en caliente de SQLite y no copiando
el archivo: la aplicacion mantiene la base abierta, y una copia de archivo
tomada mientras hay una escritura en curso puede quedar a medias. Con
`Connection.backup()` SQLite se encarga de los bloqueos y la copia siempre sale
consistente, aunque se este usando el programa.
"""

import logging
import os
import shutil
import sqlite3
import subprocess
import sys
import time
from datetime import datetime, date
from pathlib import Path

from config import BACKUPS_DIR, BACKUPS_AUTOMATICAS_A_CONSERVAR, DB_PATH

log = logging.getLogger("dm.respaldos")

# Cuanto se espera a que otro programa suelte la base antes de rendirse. Sin
# limite, un archivo bloqueado dejaba la copia (y la ventana) esperando para siempre.
ESPERA_MAXIMA_SEGUNDOS = 15

# Sufijo de los archivos a medio escribir. No terminan en .db, asi que nunca
# aparecen en la lista de copias ni se pueden confundir con una copia buena.
SUFIJO_PARCIAL = ".parcial"

# Prefijo -> etiqueta para la pantalla. Solo las automaticas entran en la
# rotacion; el resto se conservan hasta que el usuario las borre a mano.
TIPOS = {
    "auto": "Automática",
    "manual": "Manual",
    "importada": "Importada",
    "previa": "Previa a restaurar",
}

# Prefijo de nombre de las copias: dm_tipo_AAAA-MM-DD_HHMMSS.db
PREFIJOS_COPIA = ("dm",)
PREFIJO_NUEVO = "dm"

# Tablas que debe tener un archivo para aceptarlo como base valida. Sin esta
# comprobacion, importar el .db equivocado dejaria el programa en un estado roto.
TABLAS_ESPERADAS = {"productos", "clientes", "ventas", "deudas"}

# Lo unico que sobrevive a un borrado total: "configuracion", la tabla generica
# de ajustes del negocio (clave/valor). No son datos del dia a dia: perderlos
# solo seria una molestia.
TABLAS_QUE_SOBREVIVEN = {"configuracion"}

# Para "limpiar manteniendo productos": lo de arriba, mas el catalogo completo
# (el producto, sus categorias y sus presentaciones). El stock vive en la
# columna `productos.stock`, no en el historial de movimientos, asi que no
# hace falta conservar `movimientos_inventario` para que las cantidades queden
# intactas.
TABLAS_DE_CATALOGO = {"productos", "categorias", "presentaciones_producto"}


def _marca_de_tiempo() -> str:
    return datetime.now().strftime("%Y-%m-%d_%H%M%S")


def _ruta_libre(carpeta: Path, tipo: str) -> Path:
    """Ruta de destino que todavia no existe.

    La marca de tiempo llega solo al segundo, asi que dos copias seguidas
    caerian en el mismo nombre y una borraria a la otra sin avisar.
    """
    base = f"{PREFIJO_NUEVO}_{tipo}_{_marca_de_tiempo()}"
    destino = carpeta / f"{base}.db"
    intento = 2
    while destino.exists():
        destino = carpeta / f"{base}-{intento}.db"
        intento += 1
    return destino


def _copiar_base(origen: Path, destino: Path) -> None:
    """Respaldo en caliente: seguro aunque la aplicacion tenga la base abierta.

    Si otro programa tiene la base bloqueada, `Connection.backup` reintenta sin
    limite; el callback de progreso (se llama tras cada intento, tambien los
    fallidos) corta la espera pasado ESPERA_MAXIMA_SEGUNDOS."""
    limite = time.monotonic() + ESPERA_MAXIMA_SEGUNDOS

    def _no_esperar_para_siempre(estado, restantes, total):
        if estado in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED) and time.monotonic() > limite:
            raise sqlite3.OperationalError("la base de datos está ocupada por otro programa")

    con_origen = sqlite3.connect(f"file:{origen}?mode=ro", uri=True)
    try:
        con_destino = sqlite3.connect(destino)
        try:
            with con_destino:
                con_origen.backup(con_destino, progress=_no_esperar_para_siempre)
        finally:
            con_destino.close()
    finally:
        con_origen.close()


def _ruta_de_copia(nombre) -> Path | None:
    """La ruta de una copia por su nombre, o None si el nombre no es el de un
    archivo de la carpeta de copias. Un nombre como '..\\otra.db' o una ruta
    absoluta apuntaria fuera de ella (y eliminar() lo borraria)."""
    if not isinstance(nombre, str) or not nombre or nombre != Path(nombre).name:
        return None
    if "/" in nombre or "\\" in nombre or not nombre.lower().endswith(".db"):
        return None
    return BACKUPS_DIR / nombre


def _temporal_junto_a_la_base() -> Path:
    """Archivo de trabajo en la misma carpeta (y volumen) que la base, para que el
    reemplazo final sea atomico."""
    return DB_PATH.with_name(DB_PATH.name + SUFIJO_PARCIAL)


def _fecha_de_nombre(archivo: Path) -> datetime | None:
    """Fecha a partir del nombre (dm_tipo_AAAA-MM-DD_HHMMSS).

    No se usa la fecha del sistema de archivos porque al importar se conserva la
    del archivo de origen, y la fila mostraria una fecha distinta a la de su
    propio nombre.
    """
    partes = archivo.stem.split("_")
    if len(partes) < 4:
        return None
    hora = partes[3].split("-")[0]  # descarta el sufijo -2 de nombres repetidos
    try:
        return datetime.strptime(f"{partes[2]} {hora}", "%Y-%m-%d %H%M%S")
    except ValueError:
        return None


def _es_base_valida(ruta: Path) -> bool:
    """Es una base de DM, se puede leer y esta sana por dentro.

    Tener las tablas no basta: una copia con una pagina danada las muestra y
    aun asi, restaurada, deja la aplicacion con una base corrupta."""
    try:
        con = sqlite3.connect(f"file:{ruta}?mode=ro", uri=True)
        try:
            tablas = {
                fila[0]
                for fila in con.execute("SELECT name FROM sqlite_master WHERE type='table'")
            }
            if not TABLAS_ESPERADAS.issubset(tablas):
                return False
            return [f[0] for f in con.execute("PRAGMA integrity_check")] == ["ok"]
        finally:
            con.close()
    except sqlite3.Error:
        return False


def _poner_como_base_activa(nuevo: Path) -> str | None:
    """Reemplaza la base activa por `nuevo` (un archivo ya verificado) en una sola
    operacion atomica. Devuelve el motivo del fallo, o None si todo salio bien.

    Se sueltan antes las conexiones abiertas; si no, la aplicacion seguiria
    leyendo paginas de la base anterior desde su cache. Un archivo bloqueado por
    otro programa hace fallar el reemplazo SIN tocar la base."""
    from database.db import engine

    engine.dispose()
    try:
        os.replace(nuevo, DB_PATH)
    except OSError as e:
        return str(e)
    # El diario de la base anterior no tiene sentido para el archivo nuevo: si se
    # dejara, SQLite intentaria "recuperarlo" sobre la base restaurada.
    for sufijo in ("-journal", "-wal", "-shm"):
        DB_PATH.with_name(DB_PATH.name + sufijo).unlink(missing_ok=True)
    return None


class BackupController:
    def __init__(self):
        try:
            BACKUPS_DIR.mkdir(parents=True, exist_ok=True)
            # Restos de una copia que se interrumpio (corte de luz, cierre forzado).
            for resto in BACKUPS_DIR.glob(f"*{SUFIJO_PARCIAL}"):
                resto.unlink(missing_ok=True)
            _temporal_junto_a_la_base().unlink(missing_ok=True)
        except OSError:
            log.exception("No se pudo preparar la carpeta de copias")

    # ------------------------------------------------------------------ lectura

    def carpeta(self) -> str:
        return str(BACKUPS_DIR)

    def listar(self) -> list[dict]:
        """Copias existentes, de la mas reciente a la mas antigua. Si la carpeta de copias no
        se puede usar (por ejemplo, ahi hay un archivo en vez de una carpeta) la lista sale
        vacia y el motivo queda en el registro: la pantalla de Configuracion tiene que
        poder abrirse igual para explicarlo."""
        try:
            BACKUPS_DIR.mkdir(parents=True, exist_ok=True)
            archivos = [a for p in PREFIJOS_COPIA for a in BACKUPS_DIR.glob(f"{p}_*.db")]
        except OSError:
            log.exception("No se pudo leer la carpeta de copias de seguridad %s", BACKUPS_DIR)
            return []

        copias = []
        for archivo in archivos:
            partes = archivo.stem.split("_")
            tipo = partes[1] if len(partes) > 1 and partes[1] in TIPOS else "manual"
            info = archivo.stat()
            momento = _fecha_de_nombre(archivo) or datetime.fromtimestamp(info.st_mtime)
            copias.append(
                {
                    "nombre": archivo.name,
                    "tipo": tipo,
                    "tipo_etiqueta": TIPOS.get(tipo, "Manual"),
                    "fecha": momento.strftime("%d/%m/%Y %H:%M"),
                    "fecha_orden": momento.timestamp(),
                    "tamano_kb": round(info.st_size / 1024, 1),
                }
            )

        return sorted(copias, key=lambda c: c["fecha_orden"], reverse=True)

    def resumen(self) -> dict:
        copias = self.listar()
        return {
            "carpeta": str(BACKUPS_DIR),
            "total": len(copias),
            "ultima": copias[0]["fecha"] if copias else None,
            "copias": copias,
        }

    # ------------------------------------------------------------------ crear

    def crear(self, tipo: str = "manual") -> dict:
        if not DB_PATH.exists():
            return {"ok": False, "error": "Todavía no hay una base de datos que respaldar."}

        # Se escribe con otro nombre y se renombra al terminar: si falla a mitad
        # (disco lleno, cierre), no queda en la lista una "copia" a medias.
        temporal = None
        try:
            BACKUPS_DIR.mkdir(parents=True, exist_ok=True)
            destino = _ruta_libre(BACKUPS_DIR, tipo)
            temporal = destino.with_name(destino.name + SUFIJO_PARCIAL)
            _copiar_base(DB_PATH, temporal)
            os.replace(temporal, destino)
        except (sqlite3.Error, OSError) as e:
            if temporal is not None:
                temporal.unlink(missing_ok=True)
            return {"ok": False, "error": f"No se pudo crear la copia: {e}"}

        if tipo == "auto":
            self._rotar_automaticas()

        return {"ok": True, "nombre": destino.name}

    def crear_automatica_del_dia(self) -> dict:
        """Una copia automatica por dia. Se llama al abrir la aplicacion, asi el
        respaldo no depende de que alguien se acuerde de pulsar un boton."""
        hoy = date.today()
        for copia in self.listar():
            if copia["tipo"] != "auto":
                continue
            if datetime.fromtimestamp(copia["fecha_orden"]).date() == hoy:
                return {"ok": True, "omitida": True}
        return self.crear("auto")

    def _rotar_automaticas(self) -> None:
        automaticas = [c for c in self.listar() if c["tipo"] == "auto"]
        for copia in automaticas[BACKUPS_AUTOMATICAS_A_CONSERVAR:]:
            (BACKUPS_DIR / copia["nombre"]).unlink(missing_ok=True)

    # ------------------------------------------------------------------ usar

    def restaurar(self, nombre: str) -> dict:
        """Reemplaza la base actual por una copia.

        Orden pensado para que NUNCA se pierda lo que hay:
          1. la copia elegida se valida (es de DM, se lee y esta sana por dentro);
          2. se guarda una copia previa del estado actual;
          3. la copia elegida se escribe en un archivo temporal junto a la base y
             se vuelve a validar;
          4. solo entonces el temporal reemplaza a la base, en una sola operacion
             atomica. Cualquier fallo antes de ese paso deja la base intacta;
          5. se actualiza el esquema de la base restaurada (puede venir de una
             version anterior) y, si eso falla, se vuelve a lo de antes.
        """
        origen = _ruta_de_copia(nombre)
        if origen is None:
            return {"ok": False, "error": "Ese nombre de copia no es válido."}
        if not origen.exists():
            return {"ok": False, "error": "Esa copia ya no existe."}
        if not _es_base_valida(origen):
            return {
                "ok": False,
                "error": "Ese archivo no es una base de datos de DM, o está dañado. No se cambió nada.",
            }

        previa = self.crear("previa")
        if not previa["ok"]:
            return {"ok": False, "error": f"No se restauró nada: {previa['error']}"}

        temporal = _temporal_junto_a_la_base()
        try:
            _copiar_base(origen, temporal)
            if not _es_base_valida(temporal):
                raise sqlite3.DatabaseError("la copia quedó incompleta")
        except (sqlite3.Error, OSError) as e:
            temporal.unlink(missing_ok=True)
            return {"ok": False, "error": f"No se pudo restaurar: {e}. La base actual no se tocó."}

        error = _poner_como_base_activa(temporal)
        if error:
            temporal.unlink(missing_ok=True)
            return {"ok": False, "error": f"No se pudo restaurar: {error}. La base actual no se tocó."}

        try:
            from database.db import init_db

            init_db()
        except Exception as e:  # noqa: BLE001
            log.exception("La copia restaurada no se pudo actualizar; se vuelve a la anterior")
            if self._volver_a(previa["nombre"]):
                return {
                    "ok": False,
                    "error": f"La copia no se pudo usar ({e}). Se volvió a los datos de antes.",
                }
            return {
                "ok": False,
                "error": (
                    f"La copia no se pudo usar ({e}) y no se pudo volver atrás sola. "
                    f"Restaura a mano la copia «{previa['nombre']}»."
                ),
            }

        return {"ok": True, "copia_previa": previa["nombre"]}

    def _volver_a(self, nombre_copia: str) -> bool:
        """Pone de nuevo como base activa una copia ya guardada. True si lo logra."""
        temporal = _temporal_junto_a_la_base()
        try:
            _copiar_base(BACKUPS_DIR / nombre_copia, temporal)
            if _poner_como_base_activa(temporal):
                return False
            from database.db import init_db

            init_db()
            return True
        except Exception:  # noqa: BLE001
            log.exception("No se pudo volver a la copia %s", nombre_copia)
            return False
        finally:
            temporal.unlink(missing_ok=True)

    def eliminar(self, nombre: str) -> dict:
        archivo = _ruta_de_copia(nombre)
        if archivo is None:
            return {"ok": False, "error": "Ese nombre de copia no es válido."}
        if not archivo.exists():
            return {"ok": False, "error": "Esa copia ya no existe."}
        try:
            archivo.unlink()
        except OSError as e:
            return {"ok": False, "error": f"No se pudo borrar la copia: {e}"}
        return {"ok": True}

    # ------------------------------------------------------------------ mover

    def exportar(self, nombre: str, ruta_destino: str) -> dict:
        """Saca una copia del equipo: a una USB, a una carpeta de nube, a donde sea."""
        origen = _ruta_de_copia(nombre)
        if origen is None:
            return {"ok": False, "error": "Ese nombre de copia no es válido."}
        if not origen.exists():
            return {"ok": False, "error": "Esa copia ya no existe."}
        destino = Path(ruta_destino)
        temporal = destino.with_name(destino.name + SUFIJO_PARCIAL)
        try:
            shutil.copy2(origen, temporal)
            os.replace(temporal, destino)
        except OSError as e:
            temporal.unlink(missing_ok=True)
            return {"ok": False, "error": f"No se pudo exportar: {e}"}
        return {"ok": True, "ruta": ruta_destino}

    def importar(self, ruta_origen: str) -> dict:
        """Trae una copia desde fuera y la suma a la lista, sin tocar la base
        actual: restaurarla es un paso aparte que el usuario decide."""
        origen = Path(ruta_origen)
        if not origen.exists():
            return {"ok": False, "error": "No se encontró el archivo."}
        if not _es_base_valida(origen):
            return {
                "ok": False,
                "error": "Ese archivo no es una base de datos de DM (o está dañado), así que no se importó.",
            }

        temporal = None
        try:
            BACKUPS_DIR.mkdir(parents=True, exist_ok=True)
            destino = _ruta_libre(BACKUPS_DIR, "importada")
            temporal = destino.with_name(destino.name + SUFIJO_PARCIAL)
            shutil.copy2(origen, temporal)
            os.replace(temporal, destino)
        except OSError as e:
            if temporal is not None:
                temporal.unlink(missing_ok=True)
            return {"ok": False, "error": f"No se pudo importar: {e}"}

        return {"ok": True, "nombre": destino.name}

    # ------------------------------------------------------------------ vaciar

    def borrar_todo(self, ruta_export: str) -> dict:
        """Deja la base como recien instalada, conservando los ajustes.

        La exportacion no es un extra: es la condicion para borrar. Si falla
        (ruta invalida, USB sin espacio, permisos) no se toca ni una fila, para
        que sea imposible quedarse sin datos y sin respaldo. Ademas se guarda
        una copia en la carpeta de la aplicacion, por si el archivo exportado
        se pierde.
        """
        return self._vaciar(ruta_export, TABLAS_QUE_SOBREVIVEN)

    def limpiar_manteniendo_productos(self, ruta_export: str) -> dict:
        """Igual que `borrar_todo`, pero conserva el catalogo de productos
        (con su stock, categorias y presentaciones): borra ventas, clientes,
        fiados, recibos, caja, pedidos e historial, nada mas."""
        return self._vaciar(ruta_export, TABLAS_QUE_SOBREVIVEN | TABLAS_DE_CATALOGO)

    def _vaciar(self, ruta_export: str, tablas_que_sobreviven: set[str]) -> dict:
        if not DB_PATH.exists():
            return {"ok": False, "error": "Todavía no hay una base de datos que borrar."}
        if not str(ruta_export).strip():
            return {"ok": False, "error": "Hay que elegir dónde guardar la copia antes de borrar."}

        destino = Path(ruta_export)
        try:
            if destino.resolve() == DB_PATH.resolve():
                return {
                    "ok": False,
                    "error": "No se borró nada: la copia no puede guardarse encima de la base que está en uso.",
                }
            destino.parent.mkdir(parents=True, exist_ok=True)
            _copiar_base(DB_PATH, destino)
        except (sqlite3.Error, OSError) as e:
            return {"ok": False, "error": f"No se borró nada: falló la copia a «{destino}» ({e})."}

        previa = self.crear("previa")
        if not previa["ok"]:
            return {"ok": False, "error": f"No se borró nada: {previa['error']}"}

        # Igual que al restaurar: sin soltar las conexiones, la aplicacion
        # seguiria trabajando con paginas de la base anterior desde su cache.
        from database.db import engine

        engine.dispose()

        try:
            con = sqlite3.connect(DB_PATH)
            try:
                tablas = [
                    fila[0]
                    for fila in con.execute(
                        "SELECT name FROM sqlite_master WHERE type='table' "
                        "AND name NOT LIKE 'sqlite_%'"
                    )
                    if fila[0] not in tablas_que_sobreviven
                ]

                borradas = {}
                # Las claves foraneas se apagan durante el vaciado: con ellas
                # activas habria que borrar en un orden exacto y cualquier
                # relacion nueva volveria a romperlo. Al terminar no queda nada
                # a que apuntar, asi que no puede haber referencias huerfanas.
                con.execute("PRAGMA foreign_keys=OFF")
                with con:
                    for tabla in tablas:
                        # El nombre sale del propio sqlite_master (no de un usuario), pero la
                        # base puede venir de una copia importada: se escapan las comillas.
                        ident = '"' + tabla.replace('"', '""') + '"'
                        n = con.execute(f"SELECT COUNT(*) FROM {ident}").fetchone()[0]  # nosec B608
                        con.execute(f"DELETE FROM {ident}")  # nosec B608
                        if n:
                            borradas[tabla] = n
                    # Sin esto los ids seguirian donde quedaron y el primer
                    # producto nuevo no empezaria en 1.
                    if con.execute(
                        "SELECT name FROM sqlite_master WHERE type='table' AND name='sqlite_sequence'"
                    ).fetchone():
                        marcadores = ",".join("?" for _ in tablas)
                        # solo '?' repetidos: los nombres viajan como parametros
                        con.execute(f"DELETE FROM sqlite_sequence WHERE name IN ({marcadores})", tablas)  # nosec B608
                    # Si el catalogo sobrevive, su stock tambien: sin un asiento de
                    # apertura por producto, la suma de movimientos (ahora vacia) no
                    # lo explicaria y el cuadre los marcaria todos como descuadrados.
                    if "productos" in tablas_que_sobreviven:
                        ahora = datetime.now().isoformat(sep=" ", timespec="seconds")
                        con.execute(
                            """
                            INSERT INTO movimientos_inventario
                                (producto_id, tipo, cantidad, stock_resultante, fecha, motivo)
                            SELECT id, 'AJUSTE', stock, stock, ?,
                                   'Saldo inicial al empezar a registrar los movimientos'
                            FROM productos WHERE stock <> 0
                            """,
                            (ahora,),
                        )
                con.execute("PRAGMA foreign_keys=ON")
                con.execute("VACUUM")  # devuelve al disco el espacio liberado
            finally:
                con.close()
        except sqlite3.Error as e:
            return {
                "ok": False,
                "error": f"La base quedó a medio borrar ({e}). Restaura la copia «{previa['nombre']}».",
            }

        return {
            "ok": True,
            "ruta": str(destino),
            "copia_previa": previa["nombre"],
            "filas_borradas": sum(borradas.values()),
            "tablas": len(borradas),
        }

    def abrir_carpeta(self) -> dict:
        BACKUPS_DIR.mkdir(parents=True, exist_ok=True)
        try:
            if sys.platform == "win32":
                subprocess.Popen(["explorer", str(BACKUPS_DIR)])
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(BACKUPS_DIR)])
            else:
                subprocess.Popen(["xdg-open", str(BACKUPS_DIR)])
        except OSError as e:
            return {"ok": False, "error": f"No se pudo abrir la carpeta: {e}"}
        return {"ok": True}
