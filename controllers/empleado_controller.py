from sqlalchemy.orm import joinedload

from database.db import SessionLocal
from models.empleado import Empleado
from models.zona import Zona


class EmpleadoController:
    def listar(self) -> list[Empleado]:
        with SessionLocal() as session:
            return list(
                session.query(Empleado)
                .options(joinedload(Empleado.zona))
                .order_by(Empleado.nombre)
                .all()
            )

    def _obtener_o_crear_zona(self, session, nombre_zona: str) -> Zona:
        nombre_zona = nombre_zona.strip()
        zona = session.query(Zona).filter(Zona.nombre.ilike(nombre_zona)).first()
        if zona is None:
            zona = Zona(nombre=nombre_zona)
            session.add(zona)
            session.flush()
        return zona

    def crear(self, datos: dict) -> Empleado:
        with SessionLocal() as session:
            zona = self._obtener_o_crear_zona(session, datos["zona"])
            empleado = Empleado(
                nombre=datos["nombre"],
                identificacion=datos["identificacion"],
                telefono=datos.get("telefono") or None,
                correo=datos["correo"],
                tipo_sangre=datos.get("tipo_sangre") or None,
                departamento=datos["departamento"],
                municipio=datos["municipio"],
                centro_poblado=datos.get("centro_poblado") or None,
                corregimiento=datos.get("corregimiento") or None,
                barrio=datos.get("barrio") or None,
                direccion=datos["direccion"],
                referencia=datos.get("referencia") or None,
                zona_id=zona.id,
            )
            session.add(empleado)
            session.commit()
            session.refresh(empleado)
            _ = empleado.zona.nombre  # fuerza la carga antes de cerrar la sesion
            return empleado

    def editar(self, empleado_id: int, datos: dict) -> Empleado | None:
        with SessionLocal() as session:
            empleado = session.get(Empleado, empleado_id)
            if empleado is None:
                return None

            zona = self._obtener_o_crear_zona(session, datos["zona"])

            empleado.nombre = datos["nombre"]
            empleado.identificacion = datos["identificacion"]
            empleado.telefono = datos.get("telefono") or None
            empleado.correo = datos["correo"]
            empleado.tipo_sangre = datos.get("tipo_sangre") or None
            empleado.departamento = datos["departamento"]
            empleado.municipio = datos["municipio"]
            empleado.centro_poblado = datos.get("centro_poblado") or None
            empleado.corregimiento = datos.get("corregimiento") or None
            empleado.barrio = datos.get("barrio") or None
            empleado.direccion = datos["direccion"]
            empleado.referencia = datos.get("referencia") or None
            empleado.zona_id = zona.id

            session.commit()
            session.refresh(empleado)
            _ = empleado.zona.nombre  # fuerza la carga antes de cerrar la sesion
            return empleado

    def eliminar(self, empleado_id: int) -> None:
        with SessionLocal() as session:
            empleado = session.get(Empleado, empleado_id)
            if empleado is not None:
                session.delete(empleado)
                session.commit()
