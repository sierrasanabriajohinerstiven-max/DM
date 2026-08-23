"""Usuario de acceso que siempre tiene que existir.

La aplicacion no tiene pantalla de registro: las cuentas se crean con
scripts/crear_usuario.py desde la terminal. Eso deja un punto ciego — si la
base se pierde, se reinstala, o se restaura un respaldo anterior a la creacion
de las cuentas, no hay forma de entrar sin abrir una consola.

Por eso este usuario se siembra en cada arranque si no esta. El borrado de la
base tampoco lo toca (ver TABLAS_QUE_SOBREVIVEN en backup_controller), asi que
entre las dos cosas siempre queda una puerta de entrada.

Se guarda el hash de bcrypt y no la contrasena: aunque el repositorio es
privado, escribir una contrasena en el codigo fuente es algo que despues nadie
recuerda que esta ahi.
"""

from database.db import SessionLocal
from models.usuario import RolUsuario, Usuario

DOCUMENTO = "1005342152"

# bcrypt de "Stith2026": contrasena temporal de arranque, no la definitiva de
# Bluss (esa nadie mas la conocia). Cambiala desde la aplicacion apenas
# entres, y genera un hash nuevo con:
#   python -c "import bcrypt; print(bcrypt.hashpw(b'LA_NUEVA', bcrypt.gensalt()).decode())"
PASSWORD_HASH = "$2b$12$wDhQBj9gAPP.8XmNNQtnXePImeAE3woKu0xxOM4oTgclkdwfC4RL."


def asegurar_usuario_semilla() -> bool:
    """Crea el usuario si falta. Devuelve True si lo tuvo que crear.

    No toca la contrasena de un usuario que ya exista: si el dueno la cambio
    desde la base, volver a ponerle la del codigo seria deshacerle el cambio en
    cada arranque.
    """
    with SessionLocal() as session:
        existe = (
            session.query(Usuario).filter(Usuario.identificacion == DOCUMENTO).first()
        )
        if existe is not None:
            return False

        session.add(
            Usuario(
                identificacion=DOCUMENTO,
                password_hash=PASSWORD_HASH,
                rol=RolUsuario.ADMINISTRADOR,
            )
        )
        session.commit()
        return True
