"""Nombres de periodo en español, compartidos por los controladores."""

from datetime import date

MESES = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]


def nombre_periodo(periodo: date) -> str:
    """'Agosto 2026' a partir del primer dia del mes."""
    return f"{MESES[periodo.month - 1].capitalize()} {periodo.year}"
