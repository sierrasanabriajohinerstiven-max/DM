"""Ayudas cortas y transversales de la interfaz."""

from __future__ import annotations

from utils.similitud import normalizar


def pesos(valor: float | int | None) -> str:
    """"$1.234" — sin decimales, punto de miles, como en el resto de Stith."""
    return "$" + f"{round(float(valor or 0)):,}".replace(",", ".")


def rango_busqueda(texto: str, *, codigo: str, nombre: str) -> int | None:
    """Qué tan buena es la coincidencia de un producto/cliente con lo escrito.

    Menor = mejor. `None` = no coincide y no debe aparecer. (Plan §9.2.)
      0  código idéntico
      1  el nombre empieza por lo escrito
      2  una palabra del nombre empieza por lo escrito
      3  el nombre (o el código) lo contiene
    """
    q = normalizar(texto)
    if not q:
        return 3  # sin filtro: todo pasa, con la prioridad más baja
    cod = normalizar(codigo)
    nom = normalizar(nombre)

    if cod == q:
        return 0
    if nom.startswith(q):
        return 1
    if any(palabra.startswith(q) for palabra in nom.split()):
        return 2
    if q in nom or q in cod:
        return 3
    return None


def ordenar_por_busqueda(texto: str, items: list, *, codigo, nombre) -> list:
    """Filtra y ordena `items` por relevancia. `codigo`/`nombre` sacan esos
    campos de cada item (callables).

    Sin texto de búsqueda no se reordena: se respeta el orden con que vino la
    lista (que el controller ya dejó como corresponde: por fecha, por nombre…)."""
    if not normalizar(texto):
        return list(items)
    puntuados = []
    for it in items:
        r = rango_busqueda(texto, codigo=codigo(it), nombre=nombre(it))
        if r is not None:
            puntuados.append((r, normalizar(nombre(it)), it))
    puntuados.sort(key=lambda t: (t[0], t[1]))
    return [it for _, _, it in puntuados]
