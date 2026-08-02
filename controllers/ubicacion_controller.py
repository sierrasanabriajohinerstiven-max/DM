from database.db import SessionLocal
from models.ubicacion import Ubicacion


class UbicacionController:
    def listar(self) -> list[Ubicacion]:
        with SessionLocal() as session:
            return list(
                session.query(Ubicacion)
                .order_by(Ubicacion.departamento, Ubicacion.municipio)
                .all()
            )

    def crear(self, datos: dict) -> Ubicacion:
        with SessionLocal() as session:
            ubicacion = Ubicacion(
                departamento=datos["departamento"],
                municipio=datos["municipio"],
                centro_poblado=datos.get("centro_poblado") or None,
                corregimiento=datos.get("corregimiento") or None,
                barrio=datos.get("barrio") or None,
            )
            session.add(ubicacion)
            session.commit()
            session.refresh(ubicacion)
            return ubicacion

    def editar(self, ubicacion_id: int, datos: dict) -> Ubicacion | None:
        with SessionLocal() as session:
            ubicacion = session.get(Ubicacion, ubicacion_id)
            if ubicacion is None:
                return None
            ubicacion.departamento = datos["departamento"]
            ubicacion.municipio = datos["municipio"]
            ubicacion.centro_poblado = datos.get("centro_poblado") or None
            ubicacion.corregimiento = datos.get("corregimiento") or None
            ubicacion.barrio = datos.get("barrio") or None
            session.commit()
            session.refresh(ubicacion)
            return ubicacion

    def eliminar(self, ubicacion_id: int) -> None:
        with SessionLocal() as session:
            ubicacion = session.get(Ubicacion, ubicacion_id)
            if ubicacion is not None:
                session.delete(ubicacion)
                session.commit()
