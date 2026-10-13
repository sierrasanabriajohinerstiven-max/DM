"""Abre DM sobre una COPIA de la base, para mirar y probar sin tocar los datos
de verdad.

    venv\\Scripts\\pythonw scripts\\abrir_prueba.py            (reusa la copia)
    venv\\Scripts\\pythonw scripts\\abrir_prueba.py --limpio   (copia fresca de la base real)

La copia vive en  ..\\DM-sandbox\\  (al lado de esta carpeta). Se puede borrar
esa carpeta cuando se quiera: no afecta nada.
Para usar DM DE VERDAD, abrir  iniciar.bat  (o el acceso directo).
"""

import os
import shutil
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SANDBOX = RAIZ.parent / "DM-sandbox"


def _preparar() -> None:
    SANDBOX.mkdir(exist_ok=True)

    # La base de prueba se copia de la real solo la primera vez (o con --limpio):
    # así lo que se prueba de una sesión a otra no se pierde.
    destino_db = SANDBOX / "dm.db"
    if not destino_db.exists() or "--limpio" in sys.argv:
        real_db = Path.home() / "AppData" / "Local" / "DM" / "dm.db"
        if real_db.exists():
            shutil.copy2(real_db, destino_db)

    # Copias de seguridad: se traen una vez, para que la pantalla de
    # Configuración no salga vacía.
    destino_copias = SANDBOX / "Copias de seguridad"
    base = Path.home() / "Documents" / "DM" / "Copias de seguridad"
    if not destino_copias.exists() and base.exists():
        shutil.copytree(base, destino_copias)


def main() -> None:
    _preparar()
    os.environ["DM_DATA_DIR"] = str(SANDBOX)
    sys.path.insert(0, str(RAIZ))
    os.chdir(RAIZ)

    import main_qt
    main_qt.main()


if __name__ == "__main__":
    main()
