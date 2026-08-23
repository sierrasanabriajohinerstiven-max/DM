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

    # --------------------------------------------------------- administracion

    def listar(self) -> list[dict]:
        with SessionLocal() as session:
            usuarios = session.query(Usuario).order_by(Usuario.identificacion).all()
            return [
                {"id": u.id, "identificacion": u.identificacion, "rol": u.rol.value}
                for u in usuarios
            ]

    def crear(self, identificacion: str, password: str) -> dict:
        """Crea un nuevo usuario con acceso de administrador a la aplicacion.

        Solo administrador: la app ya no usa el rol de distribuidor (era del
        sistema de rutas de vendedor, que quedo dormido), asi que cualquier
        cuenta nueva que se cree desde aqui es igual de administrador que la
        que la crea."""
        identificacion = identificacion.strip()
        if not identificacion:
            return {"ok": False, "error": "El documento es obligatorio."}
        if len(password) < 6:
            return {"ok": False, "error": "La contraseña debe tener al menos 6 caracteres."}

        with SessionLocal() as session:
            existe = session.query(Usuario).filter_by(identificacion=identificacion).first()
            if existe:
                return {"ok": False, "error": f"Ya existe un usuario con el documento {identificacion}."}

            password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
            usuario = Usuario(
                identificacion=identificacion,
                password_hash=password_hash,
                rol=RolUsuario.ADMINISTRADOR,
            )
            session.add(usuario)
            session.commit()
            return {"ok": True, "id": usuario.id}

    def eliminar(self, usuario_id: int, quien_pide_identificacion: str) -> dict:
        """No deja borrar la propia cuenta con la que se esta trabajando (se
        quedaria sin como volver a entrar en ese mismo momento), ni la ultima
        cuenta que exista (la app se quedaria sin ninguna puerta de entrada)."""
        with SessionLocal() as session:
            usuario = session.get(Usuario, usuario_id)
            if usuario is None:
                return {"ok": True}

            if usuario.identificacion == quien_pide_identificacion:
                return {"ok": False, "error": "No puedes eliminar la cuenta con la que iniciaste sesión."}

            total = session.query(Usuario).count()
            if total <= 1:
                return {"ok": False, "error": "No se puede eliminar el único usuario que existe."}

            session.delete(usuario)
            session.commit()
            return {"ok": True}
