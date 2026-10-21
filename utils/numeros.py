"""Validacion de los numeros que llegan a los controllers.

La pantalla normal solo deja escribir numeros sensatos, pero un controller no
puede fiarse de eso: un import, un script o un error futuro pueden mandar NaN,
infinito, texto o un monto de otro planeta. SQLite guarda NaN como NULL (revienta
mas adelante con un error que nadie entiende) e infinito como infinito (envenena
todas las sumas), asi que se corta aqui, con un mensaje, antes de tocar la base.
"""

from __future__ import annotations

import math

# Techos de cordura, no reglas del negocio: ningun valor real de la tienda se
# acerca. Sirven para que una cifra absurda no desborde totales ni saldos.
LIMITE_DINERO = 1e12        # un billon de pesos
LIMITE_CANTIDAD = 1e9       # mil millones de unidades


def a_numero(valor) -> float | None:
    """El valor como float finito, o None si no es un numero usable (texto,
    None, NaN, infinito). Los booleanos tampoco cuentan: True no es un 1."""
    if isinstance(valor, bool):
        return None
    try:
        numero = float(valor)
    except (TypeError, ValueError, OverflowError):
        return None
    return numero if math.isfinite(numero) else None


def en_rango(valor, minimo: float, maximo: float) -> float | None:
    """Como `a_numero`, pero ademas dentro de [minimo, maximo]. None si no cumple."""
    numero = a_numero(valor)
    if numero is None or numero < minimo or numero > maximo:
        return None
    return numero


def dinero(valor) -> float | None:
    """Un monto de dinero: finito, no negativo y por debajo del techo."""
    return en_rango(valor, 0.0, LIMITE_DINERO)


def cantidad(valor) -> float | None:
    """Una cantidad de producto (>= 0) por debajo del techo."""
    return en_rango(valor, 0.0, LIMITE_CANTIDAD)
