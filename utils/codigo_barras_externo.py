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
URL_BASE = "https://world.openfoodfacts.org/api/v2/product/{codigo}.json"


def buscar_producto_externo(codigo_barras: str) -> dict | None:
    """Devuelve {'nombre', 'marca', 'categoria_sugerida'} o None si no hay
    nada que ofrecer (sin internet, sin resultado, o respuesta rara)."""
    codigo_barras = (codigo_barras or "").strip()
    # Los codigos de barras reales (EAN/UPC) son solo digitos. Cualquier otra
    # cosa no es un codigo valido para este servicio, y de paso evita mandar
    # texto arbitrario dentro de la URL.
    if not codigo_barras.isdigit():
        return None

    url = URL_BASE.format(codigo=codigo_barras)
    peticion = urllib.request.Request(url, headers={"User-Agent": "Stith-Inventario/1.0"})

    try:
        with urllib.request.urlopen(peticion, timeout=TIMEOUT_SEGUNDOS) as respuesta:
            datos = json.loads(respuesta.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError, ValueError):
        # Sin internet, servicio caido, o respuesta invalida: no es un error
        # del usuario, simplemente no hay dato externo que ofrecer.
        return None

    if datos.get("status") != 1:
        return None

    producto = datos.get("product") or {}
    nombre = (producto.get("product_name") or "").strip()
    if not nombre:
        return None

    # Muchos productos en Open Food Facts vienen con el nombre todo en minuscula.
    # No es un dato que el usuario vaya a guardar tal cual (lo revisa antes de
    # confirmar), pero arranca mejor si al menos las palabras van con mayuscula.
    if nombre.islower():
        nombre = nombre.title()

    marca = (producto.get("brands") or "").split(",")[0].strip()
    categorias = (producto.get("categories") or "").split(",")
    categoria_sugerida = categorias[-1].strip() if categorias and categorias[-1].strip() else ""

    return {
        "nombre": f"{marca} {nombre}".strip() if marca and marca.lower() not in nombre.lower() else nombre,
        "marca": marca,
        "categoria_sugerida": categoria_sugerida,
    }
