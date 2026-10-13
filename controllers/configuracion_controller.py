"""Plazo del fiado: cuantos dias tiene un cliente para pagar.

Antes era un ajuste que se cambiaba desde Configuracion (vivia en la base, en
la tabla 'configuracion', para sobrevivir a una actualizacion de la app). Se
volvio a un numero fijo en el codigo porque tocarlo movia de un plumazo la
fecha de vencimiento de todas las deudas pendientes -- tambien las de meses
anteriores -- y esa era una decision demasiado delicada para dejarla a un
campo suelto en una pantalla de ajustes.

Para cambiar el plazo del negocio hay que cambiar este numero y volver a
generar el instalador.
"""

from config import DIAS_PLAZO_FIADO


def dias_plazo_fiado(session=None) -> int:
    """Dias que tiene un cliente para pagar lo que se le fio.

    Recibe (e ignora) una sesion por compatibilidad con quien la llamaba
    cuando el plazo se leia de la base -- asi no hubo que tocar cada sitio
    que lo consulta."""
    return DIAS_PLAZO_FIADO
