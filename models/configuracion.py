from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base


class Configuracion(Base):
    """Ajustes que el usuario cambia desde la aplicacion.

    Viven en la base y no en config.py por dos razones: config.py es codigo y una
    actualizacion de la app lo sobrescribiria, y todo lo que esta en la base entra
    en las copias de seguridad y vuelve con una restauracion.

    El valor se guarda como texto y cada ajuste lo interpreta al leerlo: asi la
    tabla sirve igual para un numero, una fecha o una frase, sin migrar nada.
    """

    __tablename__ = "configuracion"

    clave: Mapped[str] = mapped_column(String(50), primary_key=True)
    valor: Mapped[str] = mapped_column(String(500), nullable=False)


CLAVE_DIAS_PLAZO_FIADO = "dias_plazo_fiado"
CLAVE_VARIOS_CICLOS_MES = "permitir_varios_ciclos_mes"
CLAVE_DIAS_ANTICIPO_CICLO = "dias_anticipo_nuevo_ciclo"


def obtener_entero(session, clave: str, por_defecto: int) -> int:
    """El ajuste como numero, o el valor de arranque si nunca se ha guardado.

    Un valor corrupto tampoco tumba la pantalla que lo pide: cae al por defecto."""
    registro = session.get(Configuracion, clave)
    if registro is None:
        return por_defecto
    try:
        return int(registro.valor)
    except (TypeError, ValueError):
        return por_defecto


def obtener_booleano(session, clave: str, por_defecto: bool) -> bool:
    """El ajuste como si/no. Se guarda como "1" o "0".

    Cualquier otro texto cae al por defecto: un valor a medio escribir no puede
    terminar activando un permiso por accidente."""
    registro = session.get(Configuracion, clave)
    if registro is None:
        return por_defecto
    if registro.valor == "1":
        return True
    if registro.valor == "0":
        return False
    return por_defecto


def guardar(session, clave: str, valor) -> None:
    registro = session.get(Configuracion, clave)
    if registro is None:
        session.add(Configuracion(clave=clave, valor=str(valor)))
    else:
        registro.valor = str(valor)
