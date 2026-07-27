from pathlib import Path

APP_NAME = "Bluss"

# Carpeta de datos del usuario (no dentro del ejecutable empaquetado)
DATA_DIR = Path.home() / "AppData" / "Local" / APP_NAME
DATA_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = DATA_DIR / "bluss.db"
DATABASE_URL = f"sqlite:///{DB_PATH}"
