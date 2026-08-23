"""Script de consola para crear usuarios (no hay registro desde la interfaz)."""

import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from database.db import init_db
from controllers.auth_controller import AuthController


def main():
    init_db()
    controller = AuthController()

    identificacion = input("Documento de identidad: ").strip()
    password = getpass.getpass("Contraseña: ")

    usuario = controller.crear_usuario(identificacion, password)
    print(f"Usuario creado: {usuario.identificacion} ({usuario.rol.value})")


if __name__ == "__main__":
    main()
