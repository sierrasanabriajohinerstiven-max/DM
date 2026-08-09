from pathlib import Path

APP_NAME = "Bluss"

# Carpeta de datos del usuario (no dentro del ejecutable empaquetado)
DATA_DIR = Path.home() / "AppData" / "Local" / APP_NAME
DATA_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = DATA_DIR / "bluss.db"
DATABASE_URL = f"sqlite:///{DB_PATH}"

# Las copias NO pueden ir junto a la base: cuando la app corre sobre el Python de
# la Microsoft Store, todo lo que se escribe en AppData\Local se redirige a la
# carpeta interna del paquete, donde el usuario nunca las encontraria. Documentos
# no sufre esa redireccion, y ademas queda a la mano y se sincroniza si hay nube.
BACKUPS_DIR = Path.home() / "Documents" / APP_NAME / "Copias de seguridad"

# Copias automaticas que se conservan antes de ir borrando las mas viejas. Las
# manuales, las importadas y las previas a una restauracion nunca se borran solas.
BACKUPS_AUTOMATICAS_A_CONSERVAR = 15

# Datos que salen impresos en el membrete de cada factura.
# Es lo unico fijo de la plantilla: el resto de campos se llenan desde la venta.
EMPRESA = {
    "nombre": "DISTRIBUCIONES BLUSS",
    "lema": "Ambientes que Enamoran",
    "ciudad": "TAME - ARAUCA",
    "direccion": "Calle 11 #4-28",
    "telefonos": ["321 480 7590", "313 748 8428"],
    "nit": "112233445-6",
    "legal": [
        "Esta factura de venta se asimila en todos sus efectos legales a una letra de cambio "
        "según el artículo 671 del Código de Comercio y demás normas concordantes.",
        "El comprador declara haber recibido a satisfacción los bienes descritos en esta "
        "factura y se obliga a pagarlos en la forma y condiciones pactadas.",
        "Conserve este documento, es la prueba de su compra y puede ser requerido para "
        "cualquier reclamación o garantía.",
        "Responsable de IVA - Actividad económica principal: Fabricación y comercialización "
        "de jabones y detergentes.",
    ],
}

# Dias que tiene un cliente para pagar un fiado, mientras nadie lo haya cambiado
# desde la aplicacion. El valor en uso vive en la tabla de configuracion; este es
# solo el punto de partida de una base recien creada.
DIAS_PLAZO_FIADO = 15

# Texto legal del listado de clientes deudores. Dice otra cosa que el de la factura:
# no acredita una compra, acredita el estado de una cuenta.
LEGAL_LISTADO_DEUDORES = [
    "Este listado es un resumen de cartera pendiente de nuestros clientes a la fecha de emisión.",
    "Agradecemos su pronta cancelación para seguir brindando un mejor servicio.",
    "Conserve este documento, es la prueba del estado de su cuenta.",
    "Responsable de IVA - Actividad económica principal: Fabricación y comercialización "
    "de jabones y detergentes.",
]

# Filas de producto que trae cada hoja de la factura.
FACTURA_FILAS_POR_HOJA = 20
# Hasta este numero de productos se comprimen las filas para no partir la factura en dos hojas.
FACTURA_MAX_COMPRIMIDO = 24
