"""Autocompletar un producto nuevo a partir de su codigo de barras, cuando hay
internet. Nunca puede bloquear el flujo de trabajo: sin conexion, con el
servicio caido, o con un codigo que nadie registro, la funcion simplemente
no encuentra nada y quien esta cargando el producto sigue a mano.

Usa Open Food Facts (https://world.openfoodfacts.org), publico y sin API key,
porque cubre bien lo que mas se escanea en una tienda: bebidas, licores,
alcohol, concentrados para mascotas y empacados en general.
"""

import json
import urllib.request
import urllib.error

TIMEOUT_SEGUNDOS = 4
# Una ficha de producto pesa unos pocos KB. Un servidor roto o malicioso no puede
# hacer que se lea (y se guarde en memoria) una respuesta enorme.
MAX_BYTES_RESPUESTA = 1_000_000
# Un EAN/UPC tiene entre 8 y 14 cifras; se deja holgura sin aceptar cualquier cosa.
MAX_CIFRAS = 20
URL_BASE = "https://world.openfoodfacts.org/api/v2/product/{codigo}.json"

# Open Food Facts entrega la unidad de la presentacion en ingles/codigo corto.
# Se traduce a las mismas palabras que ya ofrece el selector "Se controla en"
# del formulario, para que la sugerencia calce con una opcion existente.
UNIDADES_EXTERNAS = {
    "g": "gramo",
    "kg": "kilogramo",
    "ml": "mililitro",
    "cl": "mililitro",
    "l": "litro",
    "oz": "onza",
    "lb": "libra",
}


def _texto(valor) -> str:
    """El valor como texto limpio, solo si ya era texto: un numero o una lista en un
    campo que deberia ser texto se descarta en vez de romper."""
    return valor.strip() if isinstance(valor, str) else ""


def buscar_producto_externo(codigo_barras: str) -> dict | None:
    """Devuelve {'nombre', 'marca', 'categoria_sugerida', 'cantidad_valor',
    'cantidad_unidad'} o None si no hay nada que ofrecer (sin internet, sin
    resultado, o respuesta rara). Los dos ultimos van vacios si el producto
    no trae contenido neto (ej. un producto que se vende por unidad suelta)."""
    codigo_barras = (codigo_barras or "").strip()
    # Los codigos de barras reales (EAN/UPC) son solo digitos. Cualquier otra
    # cosa no es un codigo valido para este servicio, y de paso evita mandar
    # texto arbitrario dentro de la URL.
    # isdigit() solo acepta tambien digitos de otros alfabetos (arabe, devanagari...):
    # a la red solo salen cifras ASCII.
    if not (codigo_barras.isascii() and codigo_barras.isdigit()) or len(codigo_barras) > MAX_CIFRAS:
        return None

    url = URL_BASE.format(codigo=codigo_barras)
    peticion = urllib.request.Request(url, headers={"User-Agent": "DM-Inventario/1.0"})

    try:
        # URL https de host fijo con un codigo de solo cifras ASCII (validado arriba): no
        # hay esquemas file:// ni nada que venga de fuera. nosec B310
        with urllib.request.urlopen(peticion, timeout=TIMEOUT_SEGUNDOS) as respuesta:  # nosec B310
            cuerpo = respuesta.read(MAX_BYTES_RESPUESTA + 1)
        if len(cuerpo) > MAX_BYTES_RESPUESTA:
            return None
        datos = json.loads(cuerpo.decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        # Sin internet, servicio caido, o respuesta invalida (JSON roto, bytes que no
        # son texto): no es un error del usuario, simplemente no hay dato externo.
        return None

    # La respuesta puede ser cualquier JSON (una lista, un numero, null): solo un
    # objeto con status 1 y un producto que tambien sea un objeto sirve.
    if not isinstance(datos, dict) or datos.get("status") != 1:
        return None
    producto = datos.get("product")
    if not isinstance(producto, dict):
        return None

    nombre = _texto(producto.get("product_name"))
    if not nombre:
        return None

    # Muchos productos en Open Food Facts vienen con el nombre todo en minuscula.
    # No es un dato que el usuario vaya a guardar tal cual (lo revisa antes de
    # confirmar), pero arranca mejor si al menos las palabras van con mayuscula.
    if nombre.islower():
        nombre = nombre.title()

    marca = _texto(producto.get("brands")).split(",")[0].strip()

    # La primera categoria de la lista es la mas general y casi siempre la mas
    # limpia (ej. "Bebidas de cola"); las de mas adelante suelen venir con un
    # prefijo de idioma pegado (ej. "pt:bebidas cafeina") que no sirve para
    # mostrar tal cual.
    categorias = [c.strip() for c in _texto(producto.get("categories")).split(",") if c.strip()]
    categoria_sugerida = categorias[0] if categorias else ""
    if ":" in categoria_sugerida and categoria_sugerida.split(":", 1)[0].isalpha():
        categoria_sugerida = categoria_sugerida.split(":", 1)[1].strip()
    if categoria_sugerida.islower():
        categoria_sugerida = categoria_sugerida.title()

    # Contenido neto del empaque (ej. "330 ml", "1.5 l"): si Open Food Facts lo
    # trae separado en numero + unidad, se usa asi; no se intenta parsear el
    # texto libre "quantity" porque viene en formatos demasiado variados.
    cantidad_valor = producto.get("product_quantity")
    cantidad_unidad_cruda = _texto(producto.get("product_quantity_unit")).lower()
    cantidad_unidad = UNIDADES_EXTERNAS.get(cantidad_unidad_cruda, "")
    try:
        cantidad_valor = float(cantidad_valor) if cantidad_valor and cantidad_unidad else None
    except (TypeError, ValueError):
        cantidad_valor = None
    if cantidad_valor is None:
        cantidad_unidad = ""

    return {
        "nombre": f"{marca} {nombre}".strip() if marca and marca.lower() not in nombre.lower() else nombre,
        "marca": marca,
        "categoria_sugerida": categoria_sugerida,
        "cantidad_valor": cantidad_valor,
        "cantidad_unidad": cantidad_unidad,
    }
