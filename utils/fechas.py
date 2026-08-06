"""Nombres de periodo en español, compartidos por los controladores."""

from collections import Counter
from datetime import date

MESES = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]


def nombre_periodo(periodo: date) -> str:
    """'Agosto 2026' a partir del primer dia del mes."""
    return f"{MESES[periodo.month - 1].capitalize()} {periodo.year}"


def etiquetas_de_ciclos(pares: list[tuple[int, date]]) -> dict[int, str]:
    """Etiqueta de cada asignacion, indexada por su id.

    Un vendedor puede tener varios ciclos dentro del mismo mes, asi que cuando eso
    pasa se numeran: dos filas 'Agosto 2026' identicas harian imposible saber a que
    ciclo se le esta aplicando un abono.

    `pares` debe venir en orden cronologico: [(asignacion_id, periodo), ...]
    """
    ciclos_por_periodo = Counter(periodo for _, periodo in pares)
    vistos: Counter = Counter()
    etiquetas: dict[int, str] = {}

    for asignacion_id, periodo in pares:
        vistos[periodo] += 1
        base = nombre_periodo(periodo)
        etiquetas[asignacion_id] = (
            base if ciclos_por_periodo[periodo] == 1 else f"{base} · ciclo {vistos[periodo]}"
        )

    return etiquetas
