from sqlalchemy.orm import joinedload

from database.db import SessionLocal
from models.cliente import Cliente, TipoCliente, TipoDocumento
from models.zona import Zona


class ClienteController:
    def listar(self) -> list[Cliente]:
        with SessionLocal() as session:
            return list(
                session.query(Cliente)
                .options(joinedload(Cliente.zona))
                .order_by(Cliente.nombre)
                .all()
            )

    def listar_zonas(self) -> list[Zona]:
        with SessionLocal() as session:
            return list(session.query(Zona).order_by(Zona.nombre).all())

    def _obtener_o_crear_zona(self, session, nombre_zona: str) -> Zona:
        nombre_zona = nombre_zona.strip()
        zona = session.query(Zona).filter(Zona.nombre.ilike(nombre_zona)).first()
        if zona is None:
            zona = Zona(nombre=nombre_zona)
            session.add(zona)
            session.flush()
        return zona

    def crear(self, datos: dict) -> Cliente:
        with SessionLocal() as session:
            zona = self._obtener_o_crear_zona(session, datos["zona"])
            cliente = Cliente(
                tipo=TipoCliente(datos["tipo"]),
                nombre=datos["nombre"],
                tipo_documento=TipoDocumento(datos["tipo_documento"]),
                identificacion=datos["identificacion"],
                telefono=datos["telefono"],
                telefono_alterno=datos.get("telefono_alterno") or None,
                representante=datos.get("representante") or None,
                correo=datos.get("correo") or None,
                departamento=datos["departamento"],
                municipio=datos["municipio"],
                centro_poblado=datos.get("centro_poblado") or None,
                corregimiento=datos.get("corregimiento") or None,
                barrio=datos.get("barrio") or None,
                direccion=datos["direccion"],
                referencia=datos.get("referencia") or None,
                zona_id=zona.id,
            )
            session.add(cliente)
            session.commit()
            session.refresh(cliente)
            _ = cliente.zona.nombre  # fuerza la carga antes de cerrar la sesion
            return cliente

    def editar(self, cliente_id: int, datos: dict) -> Cliente | None:
        with SessionLocal() as session:
            cliente = session.get(Cliente, cliente_id)
            if cliente is None:
                return None

            zona = self._obtener_o_crear_zona(session, datos["zona"])

            cliente.tipo = TipoCliente(datos["tipo"])
            cliente.nombre = datos["nombre"]
            cliente.tipo_documento = TipoDocumento(datos["tipo_documento"])
            cliente.identificacion = datos["identificacion"]
            cliente.telefono = datos["telefono"]
            cliente.telefono_alterno = datos.get("telefono_alterno") or None
            cliente.representante = datos.get("representante") or None
            cliente.correo = datos.get("correo") or None
            cliente.departamento = datos["departamento"]
            cliente.municipio = datos["municipio"]
            cliente.centro_poblado = datos.get("centro_poblado") or None
            cliente.corregimiento = datos.get("corregimiento") or None
            cliente.barrio = datos.get("barrio") or None
            cliente.direccion = datos["direccion"]
            cliente.referencia = datos.get("referencia") or None
            cliente.zona_id = zona.id

            session.commit()
            session.refresh(cliente)
            _ = cliente.zona.nombre  # fuerza la carga antes de cerrar la sesion
            return cliente

    def eliminar(self, cliente_id: int) -> None:
        with SessionLocal() as session:
            cliente = session.get(Cliente, cliente_id)
            if cliente is not None:
                session.delete(cliente)
                session.commit()
