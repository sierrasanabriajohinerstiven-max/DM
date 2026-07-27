import bcrypt

from database.db import SessionLocal
from models.usuario import RolUsuario, Usuario


class AuthController:
    def autenticar(self, identificacion: str, password: str) -> Usuario | None:
        with SessionLocal() as session:
            usuario = session.query(Usuario).filter_by(identificacion=identificacion).first()
            if usuario is None:
                return None
            if not bcrypt.checkpw(password.encode(), usuario.password_hash.encode()):
                return None
            session.expunge(usuario)
            return usuario

    def crear_usuario(
        self, identificacion: str, password: str, rol: RolUsuario, empleado_id: int | None = None
    ) -> Usuario:
        with SessionLocal() as session:
            password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
            usuario = Usuario(
                identificacion=identificacion,
                password_hash=password_hash,
                rol=rol,
                empleado_id=empleado_id,
            )
            session.add(usuario)
            session.commit()
            session.refresh(usuario)
            return usuario
