from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

from datetime import date

from config import EMPRESA
from database.db import SessionLocal
from models.consecutivo import siguiente_numero_listado
from models.cliente import Cliente, TipoCliente, TipoDocumento
from models.deuda import Deuda
from models.venta import Venta
from models.zona import Zona


def _en_plural(cantidad: int, singular: str, plural: str) -> str:
    return f"{cantidad} {singular if cantidad == 1 else plural}"


# Cliente generico para la venta de mostrador: en un supermercado no todo el que
# compra se registra, y obligarlo dejaria la fila parada. Se usa un documento fijo
# para que sea siempre el mismo registro (se crea la primera vez que hace falta) y
# nunca aparece en el listado de clientes ni en el buscador: no es una persona,
# es donde caen las ventas de alguien que no quiso o no necesito registrarse.
IDENTIFICACION_MOSTRADOR = "0000000000"


class ClienteController:
    def listar(self) -> list[Cliente]:
        with SessionLocal() as session:
            return list(
                session.query(Cliente)
                .options(joinedload(Cliente.zona))
                .filter(Cliente.identificacion != IDENTIFICACION_MOSTRADOR)
                .order_by(Cliente.nombre)
                .all()
            )

    def obtener_o_crear_mostrador(self, session) -> Cliente:
        cliente = (
            session.query(Cliente)
            .filter(Cliente.identificacion == IDENTIFICACION_MOSTRADOR)
            .first()
        )
        if cliente is None:
            cliente = Cliente(
                tipo=TipoCliente.NATURAL,
                nombre="Cliente de mostrador",
                tipo_documento=TipoDocumento.CC,
                identificacion=IDENTIFICACION_MOSTRADOR,
                telefono="",
                es_reparto=False,
            )
            session.add(cliente)
            session.flush()
        return cliente

    def listar_zonas(self) -> list[Zona]:
        with SessionLocal() as session:
            return list(session.query(Zona).order_by(Zona.nombre).all())

    def _obtener_o_crear_zona(self, session, nombre_zona: str) -> Zona | None:
        nombre_zona = (nombre_zona or "").strip()
        if not nombre_zona:
            return None
        zona = session.query(Zona).filter(Zona.nombre.ilike(nombre_zona)).first()
        if zona is None:
            zona = Zona(nombre=nombre_zona)
            session.add(zona)
            session.flush()
        return zona

    def crear(self, datos: dict) -> dict:
        """Devuelve {"ok": False, "error": ...} en vez de dejar reventar una
        excepcion dentro del slot de Qt: sin esto, un documento repetido moria
        en silencio y en pantalla no pasaba nada (mismo problema que ya se
        habia resuelto para eliminar())."""
        try:
            with SessionLocal() as session:
                zona = self._obtener_o_crear_zona(session, datos.get("zona"))
                cliente = Cliente(
                    tipo=TipoCliente(datos["tipo"]),
                    nombre=datos["nombre"],
                    tipo_documento=TipoDocumento(datos["tipo_documento"]),
                    identificacion=datos["identificacion"],
                    telefono=datos["telefono"],
                    telefono_alterno=datos.get("telefono_alterno") or None,
                    es_reparto=bool(datos.get("es_reparto")),
                    es_tienda=bool(datos.get("es_tienda")),
                    representante=datos.get("representante") or None,
                    correo=datos.get("correo") or None,
                    departamento=datos.get("departamento") or None,
                    municipio=datos.get("municipio") or None,
                    centro_poblado=datos.get("centro_poblado") or None,
                    corregimiento=datos.get("corregimiento") or None,
                    barrio=datos.get("barrio") or None,
                    direccion=datos.get("direccion") or None,
                    referencia=datos.get("referencia") or None,
                    zona_id=zona.id if zona else None,
                )
                session.add(cliente)
                session.commit()
                return {"ok": True, "id": cliente.id}
        except IntegrityError:
            return {
                "ok": False,
                "error": f"Ya existe un cliente con el documento {datos.get('identificacion')}.",
            }

    def editar(self, cliente_id: int, datos: dict) -> dict:
        try:
            with SessionLocal() as session:
                cliente = session.get(Cliente, cliente_id)
                if cliente is None:
                    return {"ok": False, "error": "Ese cliente ya no existe."}

                zona = self._obtener_o_crear_zona(session, datos.get("zona"))

                cliente.tipo = TipoCliente(datos["tipo"])
                cliente.nombre = datos["nombre"]
                cliente.tipo_documento = TipoDocumento(datos["tipo_documento"])
                cliente.identificacion = datos["identificacion"]
                cliente.telefono = datos["telefono"]
                cliente.telefono_alterno = datos.get("telefono_alterno") or None
                cliente.es_reparto = bool(datos.get("es_reparto"))
                cliente.es_tienda = bool(datos.get("es_tienda"))
                cliente.representante = datos.get("representante") or None
                cliente.correo = datos.get("correo") or None
                cliente.departamento = datos.get("departamento") or None
                cliente.municipio = datos.get("municipio") or None
                cliente.centro_poblado = datos.get("centro_poblado") or None
                cliente.corregimiento = datos.get("corregimiento") or None
                cliente.barrio = datos.get("barrio") or None
                cliente.direccion = datos.get("direccion") or None
                cliente.referencia = datos.get("referencia") or None
                cliente.zona_id = zona.id if zona else None

                session.commit()
                return {"ok": True, "id": cliente.id}
        except IntegrityError:
            return {
                "ok": False,
                "error": f"Ya existe un cliente con el documento {datos.get('identificacion')}.",
            }

    def eliminar(self, cliente_id: int) -> dict:
        """Borra al cliente, salvo que tenga historial.

        Con deudas encima el borrado fallaba con una excepcion que moria dentro
        del slot de Qt, asi que en la aplicacion no pasaba nada visible. Con solo
        ventas era peor: se borraba y las facturas quedaban apuntando a un
        cliente inexistente.
        """
        with SessionLocal() as session:
            cliente = session.get(Cliente, cliente_id)
            if cliente is None:
                return {"ok": True}

            deudas = (
                session.query(func.count(Deuda.id))
                .filter(Deuda.cliente_id == cliente_id)
                .scalar()
            )
            ventas = (
                session.query(func.count(Venta.id))
                .filter(Venta.cliente_id == cliente_id)
                .scalar()
            )

            motivos = []
            if ventas:
                motivos.append(_en_plural(ventas, "venta registrada", "ventas registradas"))
            if deudas:
                motivos.append(_en_plural(deudas, "deuda", "deudas"))

            if motivos:
                return {
                    "ok": False,
                    "titulo": f"No se puede eliminar a {cliente.nombre}",
                    "error": "Tiene movimientos registrados y borrarlo dejaría "
                             "sin dueño las facturas que ya se emitieron.",
                    "detalles": motivos,
                }

            session.delete(cliente)
            session.commit()
            return {"ok": True}

    def datos_listado(self) -> dict:
        """Cabecera del listado de clientes: numero, membrete y fecha.

        Las filas las pone la pantalla, que es la que sabe con que filtro se esta
        mirando. El numero sale de la serie de listados y no de la de facturas:
        un listado es un reporte que se puede volver a emitir, y quemar un numero
        de factura cada vez que se imprime seria dejar huecos en la serie buena.
        """
        with SessionLocal() as session:
            numero = siguiente_numero_listado(session)
            session.commit()

        hoy = date.today()
        return {
            "ok": True,
            "empresa": EMPRESA,
            "titulo": "LISTADO DE CLIENTES",
            "consecutivo": f"{numero:04d}",
            "fecha": {
                "dia": f"{hoy.day:02d}",
                "mes": f"{hoy.month:02d}",
                "anio": str(hoy.year),
            },
        }
