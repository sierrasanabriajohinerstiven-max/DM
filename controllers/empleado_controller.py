from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

from database.db import SessionLocal
from models.asignacion import Asignacion
from models.deuda import Deuda
from models.empleado import Empleado
from models.venta import Venta
from models.zona import Zona


def _en_plural(cantidad: int, singular: str, plural: str) -> str:
    return f"{cantidad} {singular if cantidad == 1 else plural}" 

# Los que la tabla exige (NOT NULL). Sin esta comprobacion el fallo llegaba como
# una excepcion dentro del slot de Qt, que muere ahi: el vendedor no se guardaba
# y la pantalla no se enteraba de nada.
CAMPOS_OBLIGATORIOS = {
    "nombre": "el nombre",
    "identificacion": "el documento",
    "correo": "el correo",
    "departamento": "el departamento",
    "municipio": "el municipio",
    "direccion": "la dirección",
    "zona": "la zona",
}


def _faltantes(datos: dict) -> str | None:
    faltan = [
        etiqueta
        for clave, etiqueta in CAMPOS_OBLIGATORIOS.items()
        if not str(datos.get(clave) or "").strip()
    ]
    if not faltan:
        return None
    if len(faltan) == 1:
        return f"Falta {faltan[0]}."
    return "Faltan " + ", ".join(faltan[:-1]) + f" y {faltan[-1]}."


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

    def crear(self, datos: dict) -> dict:
        error = _faltantes(datos)
        if error:
            return {"ok": False, "error": error}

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
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                # Lo unico unico de la tabla es el documento.
                return {
                    "ok": False,
                    "error": f"Ya hay un vendedor registrado con el documento {datos['identificacion']}.",
                }
            return {"ok": True}

    def editar(self, empleado_id: int, datos: dict) -> dict:
        error = _faltantes(datos)
        if error:
            return {"ok": False, "error": error}

        with SessionLocal() as session:
            empleado = session.get(Empleado, empleado_id)
            if empleado is None:
                return {"ok": False, "error": "Ese vendedor ya no existe."}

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

            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                return {
                    "ok": False,
                    "error": f"Ya hay otro vendedor con el documento {datos['identificacion']}.",
                }
            return {"ok": True}

    def eliminar(self, empleado_id: int) -> dict:
        """Borra al vendedor, salvo que su historial dependa de el.

        Antes esto borraba a secas. Con movimientos encima, SQLAlchemy intentaba
        dejar huerfanas sus asignaciones poniendoles el empleado_id en nulo, la
        columna no lo admite y la excepcion se moria dentro del slot de Qt: en la
        aplicacion empaquetada no pasaba absolutamente nada, ni mensaje ni fila
        borrada. Y con las ventas era peor, porque esas si se borraban y dejaban
        facturas apuntando a un vendedor que ya no existe.
        """
        with SessionLocal() as session:
            empleado = session.get(Empleado, empleado_id)
            if empleado is None:
                return {"ok": True}

            asignaciones = (
                session.query(func.count(Asignacion.id))
                .filter(Asignacion.empleado_id == empleado_id)
                .scalar()
            )
            deudas = (
                session.query(func.count(Deuda.id))
                .filter(Deuda.empleado_id == empleado_id)
                .scalar()
            )
            ventas = (
                session.query(func.count(Venta.id))
                .filter(Venta.empleado_id == empleado_id)
                .scalar()
            )

            motivos = []
            if asignaciones:
                motivos.append(_en_plural(asignaciones, "asignación de mercancía",
                                          "asignaciones de mercancía"))
            if ventas:
                motivos.append(_en_plural(ventas, "venta", "ventas"))
            if deudas:
                motivos.append(_en_plural(deudas, "deuda a su nombre",
                                          "deudas a su nombre"))

            if motivos:
                return {
                    "ok": False,
                    "titulo": f"No se puede eliminar a {empleado.nombre}",
                    "error": "Tiene movimientos registrados y borrarlo dejaría "
                             "sin dueño los documentos que ya se emitieron.",
                    "detalles": motivos,
                }

            session.delete(empleado)
            session.commit()
            return {"ok": True}
