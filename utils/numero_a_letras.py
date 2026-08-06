"""Convierte montos a palabras para la linea 'TOTAL EN LETRAS' de la factura."""

_UNIDADES = [
    "", "uno", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve",
    "diez", "once", "doce", "trece", "catorce", "quince", "dieciséis", "diecisiete",
    "dieciocho", "diecinueve", "veinte", "veintiuno", "veintidós", "veintitrés",
    "veinticuatro", "veinticinco", "veintiséis", "veintisiete", "veintiocho", "veintinueve",
]

_DECENAS = [
    "", "", "veinte", "treinta", "cuarenta", "cincuenta",
    "sesenta", "setenta", "ochenta", "noventa",
]

_CENTENAS = [
    "", "ciento", "doscientos", "trescientos", "cuatrocientos", "quinientos",
    "seiscientos", "setecientos", "ochocientos", "novecientos",
]


def _apocope(texto: str) -> str:
    """'uno' se acorta a 'un' cuando acompaña a un sustantivo: veintiún mil, un millón."""
    if texto.endswith("veintiuno"):
        return texto[: -len("veintiuno")] + "veintiún"
    if texto.endswith("uno"):
        return texto[:-3] + "un"
    return texto


def _centenas(n: int) -> str:
    """0 a 999."""
    if n == 0:
        return ""
    if n == 100:
        return "cien"

    centena, resto = divmod(n, 100)
    partes = []
    if centena:
        partes.append(_CENTENAS[centena])

    if resto < 30:
        if resto:
            partes.append(_UNIDADES[resto])
    else:
        decena, unidad = divmod(resto, 10)
        partes.append(_DECENAS[decena] + (f" y {_UNIDADES[unidad]}" if unidad else ""))

    return " ".join(partes)


def _grupo_miles(n: int) -> str:
    """0 a 999.999."""
    miles, resto = divmod(n, 1000)
    partes = []

    if miles == 1:
        partes.append("mil")
    elif miles:
        partes.append(f"{_apocope(_centenas(miles))} mil")

    if resto:
        partes.append(_centenas(resto))

    return " ".join(partes)


def numero_a_letras(n: int) -> str:
    """Numero entero a palabras. Soporta hasta 999.999.999."""
    n = int(n)
    if n < 0:
        return f"menos {numero_a_letras(-n)}"
    if n == 0:
        return "cero"

    millones, resto = divmod(n, 1_000_000)
    partes = []

    if millones == 1:
        partes.append("un millón")
    elif millones:
        partes.append(f"{_apocope(_grupo_miles(millones))} millones")

    if resto:
        partes.append(_grupo_miles(resto))

    return " ".join(p for p in partes if p)


def pesos_en_letras(monto: float) -> str:
    """'Treinta y ocho mil pesos m/cte.' — lo que va en la caja TOTAL EN LETRAS."""
    texto = numero_a_letras(round(monto))
    return f"{texto[0].upper()}{texto[1:]} pesos m/cte."
