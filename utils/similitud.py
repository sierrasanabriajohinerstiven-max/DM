"""Compara nombres de producto para avisar de posibles duplicados por error de tipeo.

No reemplaza la validacion de codigo de barras (esa es exacta y automatica):
esto es una segunda red para cuando alguien escribe a mano "Alcohol antiseptico
1L" dos veces con mayusculas, tildes o espacios distintos.
"""

import unicodedata
from difflib import SequenceMatcher

# Por debajo de esto dos nombres se consideran productos distintos, no un
# posible duplicado. Elegido a ojo: suficiente para pescar errores de tipeo
# sin avisar de mas entre productos que de verdad no tienen nada que ver.
UMBRAL_PARECIDO = 0.82


def normalizar(texto: str) -> str:
    """minusculas, sin tildes, sin espacios de mas: para que 'Jabón  Azul' y
    'jabon azul' comparen igual."""
    texto = texto.strip().lower()
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return " ".join(texto.split())


def parecido(a: str, b: str) -> float:
    """0.0 (nada que ver) a 1.0 (identicos), ya normalizados."""
    return SequenceMatcher(None, normalizar(a), normalizar(b)).ratio()


def posibles_duplicados(nombre: str, candidatos: list, obtener_nombre=lambda c: c.nombre) -> list:
    """De una lista de productos existentes, los que se parecen sospechosamente
    al nombre que se esta por guardar. Ordenados del mas parecido al menos."""
    resultados = []
    for candidato in candidatos:
        similitud = parecido(nombre, obtener_nombre(candidato))
        if similitud >= UMBRAL_PARECIDO:
            resultados.append((candidato, similitud))
    resultados.sort(key=lambda par: par[1], reverse=True)
    return [candidato for candidato, _ in resultados]
