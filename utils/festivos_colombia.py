"""Calendario de festivos de Colombia y calculo del ultimo dia habil de un mes."""

from datetime import date, timedelta


def _pascua(anio: int) -> date:
    """Domingo de Pascua (algoritmo de Meeus/Jones/Butcher)."""
    a = anio % 19
    b = anio // 100
    c = anio % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mes = (h + l - 7 * m + 114) // 31
    dia = ((h + l - 7 * m + 114) % 31) + 1
    return date(anio, mes, dia)


def _siguiente_lunes(d: date) -> date:
    dias_hasta_lunes = (7 - d.weekday()) % 7
    return d + timedelta(days=dias_hasta_lunes)


def festivos_colombia(anio: int) -> set[date]:
    """Festivos oficiales de Colombia para un anio dado."""
    pascua = _pascua(anio)

    fijos = {
        date(anio, 1, 1),  # Ano Nuevo
        date(anio, 5, 1),  # Dia del Trabajo
        date(anio, 7, 20),  # Independencia
        date(anio, 8, 7),  # Batalla de Boyaca
        date(anio, 12, 8),  # Inmaculada Concepcion
        date(anio, 12, 25),  # Navidad
        pascua - timedelta(days=3),  # Jueves Santo
        pascua - timedelta(days=2),  # Viernes Santo
    }

    trasladables = {
        date(anio, 1, 6),  # Reyes Magos
        date(anio, 3, 19),  # San Jose
        pascua + timedelta(days=39),  # Ascension del Senor
        pascua + timedelta(days=60),  # Corpus Christi
        pascua + timedelta(days=68),  # Sagrado Corazon
        date(anio, 6, 29),  # San Pedro y San Pablo
        date(anio, 8, 15),  # Asuncion de la Virgen
        date(anio, 10, 12),  # Dia de la Raza
        date(anio, 11, 1),  # Todos los Santos
        date(anio, 11, 11),  # Independencia de Cartagena
    }
    trasladados = {_siguiente_lunes(d) for d in trasladables}

    return fijos | trasladados


def es_dia_habil(d: date) -> bool:
    return d.weekday() < 5 and d not in festivos_colombia(d.year)


def ultimo_dia_habil_mes(anio: int, mes: int) -> date:
    if mes == 12:
        siguiente = date(anio + 1, 1, 1)
    else:
        siguiente = date(anio, mes + 1, 1)
    d = siguiente - timedelta(days=1)
    while not es_dia_habil(d):
        d -= timedelta(days=1)
    return d
