import os
from pathlib import Path

APP_NAME = "DM"

# La aplicacion se llamo "Stith" hasta 2026. Al abrir por primera vez con el
# nombre nuevo, la carpeta de datos se renombra sola (es un RENAME del directorio,
# no una copia: no se mueve ni un byte, y no se pierde nada). Si por lo que sea
# no se puede renombrar, se sigue usando la carpeta de siempre.
_NOMBRE_ANTERIOR = "Stith"


def _carpeta_de_datos(base: Path) -> Path:
    nueva = base / APP_NAME
    vieja = base / _NOMBRE_ANTERIOR
    if not nueva.exists() and vieja.exists():
        try:
            vieja.rename(nueva)
        except OSError:
            return vieja
    nueva.mkdir(parents=True, exist_ok=True)
    return nueva


# Para pruebas: si DM_DATA_DIR esta definida, todo (base y copias) va ahi y no se
# toca ninguna carpeta real del usuario.
_OVERRIDE = os.environ.get("DM_DATA_DIR")

if _OVERRIDE:
    DATA_DIR = Path(_OVERRIDE)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    BACKUPS_DIR = DATA_DIR / "Copias de seguridad"
else:
    # Carpeta de datos del usuario (no dentro del ejecutable empaquetado)
    DATA_DIR = _carpeta_de_datos(Path.home() / "AppData" / "Local")
    # Las copias NO pueden ir junto a la base: cuando la app corre sobre el Python
    # de la Microsoft Store, todo lo que se escribe en AppData\Local se redirige a
    # la carpeta interna del paquete, donde el usuario nunca las encontraria.
    # Documentos no sufre esa redireccion, y ademas queda a la mano.
    BACKUPS_DIR = _carpeta_de_datos(Path.home() / "Documents") / "Copias de seguridad"

DB_PATH = DATA_DIR / "stith.db"
DATABASE_URL = f"sqlite:///{DB_PATH}"

# Copias automaticas que se conservan antes de ir borrando las mas viejas. Las
# manuales, las importadas y las previas a una restauracion nunca se borran solas.
BACKUPS_AUTOMATICAS_A_CONSERVAR = 15

# Datos que salen impresos en el membrete de cada factura.
# Es lo unico fijo de la plantilla: el resto de campos se llenan desde la venta.
EMPRESA = {
    "nombre": "DM",
    "lema": "",
    "ciudad": "Vélez, Santander",
    "direccion": "Limoncito",
    "telefonos": ["3124447142"],
    "nit": "",
    "legal": [
        "Gracias por su compra.",
        "El cliente confirma haber recibido a satisfacción los productos de esta factura.",
        "Si esta venta fue a crédito (fiado), el cliente se compromete a pagar el saldo pendiente en el plazo acordado.",
        "Conserve este documento como soporte de su compra.",
    ],
}

# Dias que tiene un cliente para pagar un fiado. De aqui sale la fecha de
# vencimiento y el semaforo de colores del listado de clientes deudores. No es
# un ajuste de la aplicacion (ver controllers/configuracion_controller.py):
# para cambiarlo hay que tocar este numero y volver a generar el instalador.
DIAS_PLAZO_FIADO = 15

# Texto legal del listado de clientes deudores. Dice otra cosa que el de la factura:
# no acredita una compra, acredita el estado de una cuenta.
LEGAL_LISTADO_DEUDORES = [
    "Este listado es un resumen de cartera pendiente de nuestros clientes a la fecha de emisión.",
    "Agradecemos su pronta cancelación para seguir brindando un mejor servicio.",
    "Conserve este documento, es la prueba del estado de su cuenta.",
]

# Filas de producto que trae cada hoja de la factura.
FACTURA_FILAS_POR_HOJA = 20
# Hasta este numero de productos se comprimen las filas para no partir la factura en dos hojas.
FACTURA_MAX_COMPRIMIDO = 24
