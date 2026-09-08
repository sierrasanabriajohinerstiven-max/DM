import enum

from sqlalchemy import Integer, String, Enum, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base


class TipoCliente(enum.Enum):
    NATURAL = "natural"
    EMPRESA = "empresa"


class TipoDocumento(enum.Enum):
    CC = "CC"
    CE = "CE"
    TI = "TI"
    PA = "PA"
    NIT = "NIT"


class Cliente(Base):
    __tablename__ = "clientes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tipo: Mapped[TipoCliente] = mapped_column(Enum(TipoCliente), nullable=False)

    # Nombre completo (natural) o nombre de la empresa
    nombre: Mapped[str] = mapped_column(String(150), nullable=False)

    # El documento es OPCIONAL: en una tienda de barrio, de la mayoría de
    # clientes solo se sabe el nombre y el teléfono. Si se pone, no puede
    # repetirse (el índice único deja pasar varios sin documento porque en
    # SQLite dos NULL no chocan entre sí).
    tipo_documento: Mapped[TipoDocumento | None] = mapped_column(Enum(TipoDocumento), nullable=True)
    identificacion: Mapped[str | None] = mapped_column(String(30), nullable=True, unique=True)

    telefono: Mapped[str] = mapped_column(String(30), nullable=False)
    telefono_alterno: Mapped[str | None] = mapped_column(String(30), nullable=True)

    # Distingue al cliente que compra en el local del que recibe mercancia a
    # domicilio. No se infiere de la zona: un cliente de mostrador tambien
    # puede tener una direccion guardada sin que eso signifique que se le reparte.
    es_reparto: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # Un cliente que revende (otra tienda a la que se le lleva mercancia) en
    # vez de un comprador normal. No cambia como se guarda el registro, solo
    # como se ve y se filtra en la lista de Clientes.
    es_tienda: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # Solo para empresa
    representante: Mapped[str | None] = mapped_column(String(150), nullable=True)
    correo: Mapped[str | None] = mapped_column(String(150), nullable=True)

    # Ubicacion. Solo obligatoria para reparto a domicilio: un cliente de
    # mostrador (la mayoria en una tienda de barrio) no tiene por que traer
    # direccion registrada solo para poder venderle.
    #
    # Todo esto es texto libre, escrito a mano: Stith no tiene (ni necesita)
    # un catalogo de lugares como el que traia Bluss para repartir rutas de
    # vendedor. Que un dato no tenga con que compararse no lo hace menos
    # valido -- lo unico que se pierde es la sugerencia automatica al escribir.
    departamento: Mapped[str | None] = mapped_column(String(100), nullable=True)
    municipio: Mapped[str | None] = mapped_column(String(100), nullable=True)
    centro_poblado: Mapped[str | None] = mapped_column(String(150), nullable=True)
    corregimiento: Mapped[str | None] = mapped_column(String(150), nullable=True)
    barrio: Mapped[str | None] = mapped_column(String(150), nullable=True)
    direccion: Mapped[str | None] = mapped_column(String(200), nullable=True)
    referencia: Mapped[str | None] = mapped_column(String(200), nullable=True)
    # Igual que lo de arriba: una etiqueta libre para agrupar clientes, no una
    # fila de un catalogo. Antes era una tabla "zonas" aparte con su propio
    # CRUD; sin pantalla que la mantenga era una capa de mas para lo mismo.
    zona: Mapped[str | None] = mapped_column(String(100), nullable=True)

    # Notas libres, sobre todo para tiendas mayoristas ("compra los martes",
    # "plazo 30 dias", "solo efectivo"...).
    notas: Mapped[str | None] = mapped_column(String(400), nullable=True)

    deudas: Mapped[list["Deuda"]] = relationship(back_populates="cliente")
