"""Copias de seguridad de la base de datos.

Las copias se hacen con la API de respaldo en caliente de SQLite y no copiando
el archivo: la aplicacion mantiene la base abierta, y una copia de archivo
tomada mientras hay una escritura en curso puede quedar a medias. Con
`Connection.backup()` SQLite se encarga de los bloqueos y la copia siempre sale
consistente, aunque se este usando el programa.
"""

import shutil
import sqlite3
import subprocess
import sys
from datetime import datetime, date
from pathlib import Path

from config import BACKUPS_DIR, BACKUPS_AUTOMATICAS_A_CONSERVAR, DB_PATH

# Prefijo -> etiqueta para la pantalla. Solo las automaticas entran en la
# rotacion; el resto se conservan hasta que el usuario las borre a mano.
TIPOS = {
    "auto": "Automática",
    "manual": "Manual",
    "importada": "Importada",
    "previa": "Previa a restaurar",
}

# Tablas que debe tener un archivo para aceptarlo como base de Bluss. Sin esta
# comprobacion, importar el .db equivocado dejaria el programa en un estado roto.
TABLAS_ESPERADAS = {"productos", "clientes", "empleados", "ventas", "asignaciones"}


def _marca_de_tiempo() -> str:
    return datetime.now().strftime("%Y-%m-%d_%H%M%S")


def _ruta_libre(carpeta: Path, tipo: str) -> Path:
    """Ruta de destino que todavia no existe.

    La marca de tiempo llega solo al segundo, asi que dos copias seguidas
    caerian en el mismo nombre y una borraria a la otra sin avisar.
    """
    base = f"bluss_{tipo}_{_marca_de_tiempo()}"
    destino = carpeta / f"{base}.db"
    intento = 2
    while destino.exists():
        destino = carpeta / f"{base}-{intento}.db"
        intento += 1
    return destino


def _copiar_base(origen: Path, destino: Path) -> None:
    """Respaldo en caliente: seguro aunque la aplicacion tenga la base abierta."""
    con_origen = sqlite3.connect(f"file:{origen}?mode=ro", uri=True)
    try:
        con_destino = sqlite3.connect(destino)
        try:
            with con_destino:
                con_origen.backup(con_destino)
        finally:
            con_destino.close()
    finally:
        con_origen.close()


def _fecha_de_nombre(archivo: Path) -> datetime | None:
    """Fecha a partir del nombre (bluss_tipo_AAAA-MM-DD_HHMMSS).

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


def _es_base_de_bluss(ruta: Path) -> bool:
    try:
        con = sqlite3.connect(f"file:{ruta}?mode=ro", uri=True)
        try:
            tablas = {
                fila[0]
                for fila in con.execute("SELECT name FROM sqlite_master WHERE type='table'")
            }
        finally:
            con.close()
    except sqlite3.Error:
        return False
    return TABLAS_ESPERADAS.issubset(tablas)


class BackupController:
    def __init__(self):
        BACKUPS_DIR.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------ lectura

    def carpeta(self) -> str:
        return str(BACKUPS_DIR)

    def listar(self) -> list[dict]:
        """Copias existentes, de la mas reciente a la mas antigua."""
        BACKUPS_DIR.mkdir(parents=True, exist_ok=True)

        copias = []
        for archivo in BACKUPS_DIR.glob("bluss_*.db"):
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

        BACKUPS_DIR.mkdir(parents=True, exist_ok=True)
        destino = _ruta_libre(BACKUPS_DIR, tipo)

        try:
            _copiar_base(DB_PATH, destino)
        except (sqlite3.Error, OSError) as e:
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
        """Reemplaza la base actual por una copia. Antes guarda el estado actual,
        por si se restauro la copia equivocada."""
        origen = BACKUPS_DIR / nombre
        if not origen.exists():
            return {"ok": False, "error": "Esa copia ya no existe."}
        if not _es_base_de_bluss(origen):
            return {"ok": False, "error": "Ese archivo no es una base de datos de Bluss."}

        previa = self.crear("previa")
        if not previa["ok"]:
            return {"ok": False, "error": f"No se restauró nada: {previa['error']}"}

        # Se sueltan las conexiones abiertas antes de sobrescribir; si no, la
        # aplicacion seguiria leyendo paginas de la base anterior desde su cache.
        from database.db import engine

        engine.dispose()

        try:
            _copiar_base(origen, DB_PATH)
        except (sqlite3.Error, OSError) as e:
            return {"ok": False, "error": f"No se pudo restaurar: {e}"}

        return {"ok": True, "copia_previa": previa["nombre"]}

    def eliminar(self, nombre: str) -> dict:
        archivo = BACKUPS_DIR / nombre
        if not archivo.exists():
            return {"ok": False, "error": "Esa copia ya no existe."}
        archivo.unlink()
        return {"ok": True}

    # ------------------------------------------------------------------ mover

    def exportar(self, nombre: str, ruta_destino: str) -> dict:
        """Saca una copia del equipo: a una USB, a una carpeta de nube, a donde sea."""
        origen = BACKUPS_DIR / nombre
        if not origen.exists():
            return {"ok": False, "error": "Esa copia ya no existe."}
        try:
            shutil.copy2(origen, ruta_destino)
        except OSError as e:
            return {"ok": False, "error": f"No se pudo exportar: {e}"}
        return {"ok": True, "ruta": ruta_destino}

    def importar(self, ruta_origen: str) -> dict:
        """Trae una copia desde fuera y la suma a la lista, sin tocar la base
        actual: restaurarla es un paso aparte que el usuario decide."""
        origen = Path(ruta_origen)
        if not origen.exists():
            return {"ok": False, "error": "No se encontró el archivo."}
        if not _es_base_de_bluss(origen):
            return {
                "ok": False,
                "error": "Ese archivo no es una base de datos de Bluss, así que no se importó.",
            }

        BACKUPS_DIR.mkdir(parents=True, exist_ok=True)
        destino = _ruta_libre(BACKUPS_DIR, "importada")
        try:
            shutil.copy2(origen, destino)
        except OSError as e:
            return {"ok": False, "error": f"No se pudo importar: {e}"}

        return {"ok": True, "nombre": destino.name}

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
