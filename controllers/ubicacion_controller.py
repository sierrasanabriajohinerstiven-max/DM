"""Catalogo de zonas y de las ubicaciones que cada una cubre.

Una zona no es un lugar, es un grupo de lugares: la empresa reparte el
territorio en zonas y le asigna una a cada vendedor. Por eso el catalogo se
lee por zona y no como una lista plana de barrios sueltos.
"""

from sqlalchemy.orm import joinedload

from database.db import SessionLocal
from models.ubicacion import Ubicacion
from models.zona import Zona


def _fila_ubicacion(u: Ubicacion) -> dict:
    return {
        "id": u.id,
        "zona_id": u.zona_id,
        "departamento": u.departamento,
        "municipio": u.municipio,
        "centro_poblado": u.centro_poblado or "",
        "corregimiento": u.corregimiento or "",
        "barrio": u.barrio or "",
        "descripcion": u.descripcion,
    }


class UbicacionController:
    def listar(self) -> list[Ubicacion]:
        with SessionLocal() as session:
            return list(
                session.query(Ubicacion)
                .order_by(Ubicacion.departamento, Ubicacion.municipio)
                .all()
            )

    def listar_con_zona(self) -> list[dict]:
        """El catalogo tal cual, con una columna que dice a que zona pertenece."""
        with SessionLocal() as session:
            ubicaciones = (
                session.query(Ubicacion)
                .options(joinedload(Ubicacion.zona))
                .order_by(Ubicacion.departamento, Ubicacion.municipio)
                .all()
            )
            return [
                {
                    **_fila_ubicacion(u),
                    "zona": (u.zona.nombre if u.zona and u.zona.nombre else ""),
                }
                for u in ubicaciones
            ]

    def zonas_simples(self) -> list[dict]:
        """Solo id y nombre: es lo que hace falta para elegir zona al crear."""
        with SessionLocal() as session:
            return [
                {"id": z.id, "nombre": z.nombre}
                for z in session.query(Zona).order_by(Zona.nombre).all()
                if (z.nombre or "").strip()
            ]

    # ------------------------------------------------------------------ zonas

    def listar_zonas(self) -> dict:
        """Las zonas con lo que cubre cada una, mas lo que quedo sin repartir."""
        with SessionLocal() as session:
            zonas = (
                session.query(Zona)
                .options(joinedload(Zona.ubicaciones))
                .order_by(Zona.nombre)
                .all()
            )
            sin_zona = (
                session.query(Ubicacion)
                .filter(Ubicacion.zona_id.is_(None))
                .order_by(Ubicacion.departamento, Ubicacion.municipio)
                .all()
            )
            return {
                "zonas": [
                    {
                        "id": z.id,
                        # Hubo zonas que nacieron solas al escribir un nombre en una
                        # ficha, y alguna quedo sin nombre. Se muestra el hueco en
                        # vez de esconderlo, para poder arreglarlo.
                        "nombre": z.nombre or "(sin nombre)",
                        "sin_nombre": not (z.nombre or "").strip(),
                        "clientes": len(z.clientes),
                        "vendedores": len(z.empleados),
                        "ubicaciones": [_fila_ubicacion(u) for u in z.ubicaciones],
                    }
                    for z in zonas
                ],
                "sin_zona": [_fila_ubicacion(u) for u in sin_zona],
            }

    def crear_zona(self, nombre: str, ubicacion: dict | None = None) -> dict:
        """Crea la zona y, si viene, su primera ubicacion en la misma pasada."""
        nombre = (nombre or "").strip()
        if not nombre:
            return {"ok": False, "error": "La zona necesita un nombre."}

        with SessionLocal() as session:
            if session.query(Zona).filter(Zona.nombre.ilike(nombre)).first():
                return {"ok": False, "error": f"Ya existe una zona llamada «{nombre}»."}

            zona = Zona(nombre=nombre)
            session.add(zona)
            session.flush()

            if ubicacion and (ubicacion.get("departamento") or "").strip():
                falta = self._falta_en_ubicacion(ubicacion)
                if falta:
                    return {"ok": False, "error": falta}
                session.add(self._nueva_ubicacion(ubicacion, zona.id))

            session.commit()
            return {"ok": True, "zona_id": zona.id}

    def renombrar_zona(self, zona_id: int, nombre: str) -> dict:
        nombre = (nombre or "").strip()
        if not nombre:
            return {"ok": False, "error": "La zona necesita un nombre."}
        with SessionLocal() as session:
            zona = session.get(Zona, zona_id)
            if zona is None:
                return {"ok": False, "error": "No se encontró la zona."}
            otra = session.query(Zona).filter(Zona.nombre.ilike(nombre), Zona.id != zona_id).first()
            if otra is not None:
                return {"ok": False, "error": f"Ya existe una zona llamada «{nombre}»."}
            zona.nombre = nombre
            session.commit()
            return {"ok": True}

    def eliminar_zona(self, zona_id: int) -> dict:
        """Solo se borra una zona que no tenga a nadie dentro.

        Con clientes o vendedores asignados, borrarla los dejaria sin zona sin
        que nadie lo haya decidido.
        """
        with SessionLocal() as session:
            zona = session.get(Zona, zona_id)
            if zona is None:
                return {"ok": False, "error": "No se encontró la zona."}
            if zona.clientes or zona.empleados:
                return {
                    "ok": False,
                    "error": (
                        f"«{zona.nombre}» tiene {len(zona.clientes)} cliente(s) y "
                        f"{len(zona.empleados)} vendedor(es). Muévelos antes de borrarla."
                    ),
                }
            # Las ubicaciones no se borran con la zona: el lugar sigue existiendo.
            for u in zona.ubicaciones:
                u.zona_id = None
            session.delete(zona)
            session.commit()
            return {"ok": True}

    def asignar_zona(self, ubicacion_id: int, zona_id: int | None) -> dict:
        """Mete una ubicacion en una zona, o la saca si zona_id viene vacio."""
        with SessionLocal() as session:
            ubicacion = session.get(Ubicacion, ubicacion_id)
            if ubicacion is None:
                return {"ok": False, "error": "No se encontró la ubicación."}
            if zona_id and session.get(Zona, zona_id) is None:
                return {"ok": False, "error": "No se encontró la zona."}
            ubicacion.zona_id = zona_id or None
            session.commit()
            return {"ok": True}

    # ------------------------------------------------------------ ubicaciones

    CAMPOS = ("departamento", "municipio", "centro_poblado", "corregimiento", "barrio")

    @classmethod
    def _falta_en_ubicacion(cls, datos: dict) -> str:
        """Basta con uno. No se exige el juego completo porque muchas veces no
        existe: un municipio puede no tener corregimiento, y de un barrio puede
        interesar solo el nombre. Vacia del todo si es un error."""
        if any((datos.get(c) or "").strip() for c in cls.CAMPOS):
            return ""
        return "Llena al menos uno de los campos."

    @staticmethod
    def _nueva_ubicacion(datos: dict, zona_id: int | None) -> Ubicacion:
        return Ubicacion(
            zona_id=zona_id,
            departamento=(datos.get("departamento") or "").strip(),
            municipio=(datos.get("municipio") or "").strip(),
            centro_poblado=(datos.get("centro_poblado") or "").strip() or None,
            corregimiento=(datos.get("corregimiento") or "").strip() or None,
            barrio=(datos.get("barrio") or "").strip() or None,
        )

    def crear(self, datos: dict) -> dict:
        falta = self._falta_en_ubicacion(datos)
        if falta:
            return {"ok": False, "error": falta}
        with SessionLocal() as session:
            zona_id = datos.get("zona_id") or None
            if zona_id and session.get(Zona, zona_id) is None:
                return {"ok": False, "error": "No se encontró la zona."}
            session.add(self._nueva_ubicacion(datos, zona_id))
            session.commit()
            return {"ok": True}

    def editar(self, ubicacion_id: int, datos: dict) -> dict:
        falta = self._falta_en_ubicacion(datos)
        if falta:
            return {"ok": False, "error": falta}
        with SessionLocal() as session:
            ubicacion = session.get(Ubicacion, ubicacion_id)
            if ubicacion is None:
                return {"ok": False, "error": "No se encontró la ubicación."}
            ubicacion.departamento = (datos.get("departamento") or "").strip()
            ubicacion.municipio = (datos.get("municipio") or "").strip()
            ubicacion.centro_poblado = (datos.get("centro_poblado") or "").strip() or None
            ubicacion.corregimiento = (datos.get("corregimiento") or "").strip() or None
            ubicacion.barrio = (datos.get("barrio") or "").strip() or None
            if "zona_id" in datos:
                ubicacion.zona_id = datos.get("zona_id") or None
            session.commit()
            return {"ok": True}

    def eliminar(self, ubicacion_id: int) -> None:
        with SessionLocal() as session:
            ubicacion = session.get(Ubicacion, ubicacion_id)
            if ubicacion is not None:
                session.delete(ubicacion)
                session.commit()
