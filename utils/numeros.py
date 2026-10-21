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


def repartir_proporcional(total: float, pesos: list[float]) -> list[float]:
    """Reparte `total` entre varias partes en proporcion a `pesos`, de modo que las partes
    SUMEN EXACTAMENTE `total` (metodo del mayor resto).

    Se reparte en pesos enteros cuando `total` es un numero entero de pesos (siempre, desde
    la pantalla) y en centavos si no. Redondear cada parte por separado (lo que se hacia)
    dejaba la suma 1, 2 o 3 pesos arriba o abajo del total: una venta de 24.493 pagando
    3.499 dejaba una deuda de 20.995 en vez de 20.994."""
    if not pesos:
        return []
    base = sum(pesos)
    if total <= 0 or base <= 0:
        return [0.0] * len(pesos)
    unidad = 1.0 if abs(total - round(total)) < 1e-9 else 0.01
    n_total = round(total / unidad)
    cuotas = [n_total * p / base for p in pesos]
    partes = [math.floor(c) for c in cuotas]
    faltan = n_total - sum(partes)
    for i in sorted(range(len(cuotas)), key=lambda k: cuotas[k] - partes[k], reverse=True)[:faltan]:
        partes[i] += 1
    return [p * unidad for p in partes]
