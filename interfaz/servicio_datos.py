"""Llama a los controllers sin congelar la ventana.

EL PROBLEMA QUE RESUELVE
-----------------------
En la app vieja, cada vez que se abría un apartado el JavaScript llamaba a un
método del puente, que consultaba la base de forma SÍNCRONA y devolvía un JSON
grande. Durante esos 150-250 ms la ventana quedaba tiesa.

CÓMO
----
`ejecutar(fn, *args, al_terminar=..., al_fallar=...)` corre `fn(*args)` en un
hilo del pool y entrega el resultado de vuelta en el hilo de la interfaz por
señal. La pantalla, mientras tanto, muestra "cargando…".

REGLAS AL USARLO
----------------
- `fn` es un método de un controller (o algo que abre su propia `SessionLocal`).
  Nunca se le pasan objetos ORM entre hilos: solo datos sueltos (ids, textos) a
  la ida, y el `dict` que el controller ya devuelve a la vuelta.
- Como Stith es de un solo usuario, encima se puede CACHEAR lo que no cambia
  (catálogo, clientes, categorías) con `Cache`, e invalidarlo cuando una acción
  lo modifica. Igual que ya hacía Inventario en la v1.0.3.
"""

from __future__ import annotations

import logging
import traceback
from typing import Any, Callable

from PySide6.QtCore import QObject, QRunnable, QThreadPool, QTimer, Signal

log = logging.getLogger("stith.datos")


class _Senales(QObject):
    termino = Signal(object)   # el resultado de fn(*args)
    fallo = Signal(str)        # un mensaje ya legible


class _Tarea(QRunnable):
    def __init__(self, fn: Callable[..., Any], args: tuple, kwargs: dict):
        super().__init__()
        self._fn = fn
        self._args = args
        self._kwargs = kwargs
        self.senales = _Senales()
        # Qt borra el QRunnable al terminar run(); sin esto, el _Senales (que es
        # de quien sale la señal en cola hacia el hilo de la interfaz) se
        # destruiría a veces antes de que esa señal se entregue -> "Internal C++
        # object already deleted". El ServicioDatos lo mantiene vivo a mano.
        self.setAutoDelete(False)

    def run(self) -> None:  # corre en un hilo del pool
        try:
            resultado = self._fn(*self._args, **self._kwargs)
        except Exception:  # noqa: BLE001
            # El detalle va al registro (utils/registro); a la pantalla solo un
            # mensaje que no asuste. Que un fallo de fondo no reviente en un
            # slot de Qt y se pierda fue justo lo que escondió bugs en la vieja.
            log.error("Fallo en tarea de fondo:\n%s", traceback.format_exc())
            self.senales.fallo.emit(
                "No se pudo completar la operación. Intenta de nuevo; si sigue "
                "fallando, revisa el archivo de registro."
            )
            return
        self.senales.termino.emit(resultado)


class ServicioDatos(QObject):
    """Punto único por el que la interfaz habla con los controllers."""

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)
        self._pool = QThreadPool.globalInstance()
        self.cache = Cache()
        self._vivas: set[_Tarea] = set()   # tareas en vuelo, para que no las recoja el GC

    def ejecutar(
        self,
        fn: Callable[..., Any],
        *args: Any,
        al_terminar: Callable[[Any], None] | None = None,
        al_fallar: Callable[[str], None] | None = None,
        **kwargs: Any,
    ) -> None:
        """Corre `fn(*args, **kwargs)` en segundo plano.

        `al_terminar(resultado)` y `al_fallar(mensaje)` se llaman en el hilo de
        la interfaz, así que pueden tocar widgets sin problema.
        """
        tarea = _Tarea(fn, args, kwargs)
        self._vivas.add(tarea)
        if al_terminar is not None:
            tarea.senales.termino.connect(al_terminar)
        if al_fallar is not None:
            tarea.senales.fallo.connect(al_fallar)
        # Al final del todo, soltar la referencia (después de correr los slots de
        # arriba: durante la emisión Qt sostiene al emisor, así que es seguro).
        tarea.senales.termino.connect(lambda _=None, t=tarea: self._vivas.discard(t))
        tarea.senales.fallo.connect(lambda _=None, t=tarea: self._vivas.discard(t))
        self._pool.start(tarea)

    def ejecutar_cacheado(
        self,
        clave: str,
        fn: Callable[..., Any],
        *args: Any,
        al_terminar: Callable[[Any], None] | None = None,
        al_fallar: Callable[[str], None] | None = None,
        **kwargs: Any,
    ) -> None:
        """Como `ejecutar`, pero si `clave` ya está en caché entrega eso al
        instante (sin ir a la base) y no vuelve a consultar hasta que alguien
        haga `cache.invalidar(clave)`.

        Para lo que casi no cambia y se pide en cada pantalla: el catálogo, los
        clientes. Stith es de un solo usuario, así que la caché no se queda
        vieja mientras nadie más toca la base."""
        en_cache = self.cache.obtener(clave)
        if en_cache is not None:
            if al_terminar is not None:
                # en el próximo turno del bucle, para no llamar de vuelta
                # dentro del mismo stack que pidió los datos
                QTimer.singleShot(0, lambda: al_terminar(en_cache))
            return

        def guardar_y_seguir(resultado: Any) -> None:
            self.cache.guardar(clave, resultado)
            if al_terminar is not None:
                al_terminar(resultado)

        self.ejecutar(fn, *args, al_terminar=guardar_y_seguir, al_fallar=al_fallar, **kwargs)

    def esperar_a_que_termine_todo(self, ms: int = 5000) -> bool:
        """Para el cierre ordenado: no dejar hilos vivos al salir."""
        return self._pool.waitForDone(ms)


class Cache:
    """Memoria de lo que no cambia entre pantallas. Se borra por clave cuando
    una acción modifica esa parte (p. ej. al crear un producto se invalida
    'productos')."""

    def __init__(self) -> None:
        self._datos: dict[str, Any] = {}

    def obtener(self, clave: str) -> Any | None:
        return self._datos.get(clave)

    def guardar(self, clave: str, valor: Any) -> None:
        self._datos[clave] = valor

    def invalidar(self, *claves: str) -> None:
        if not claves:
            self._datos.clear()
            return
        for clave in claves:
            self._datos.pop(clave, None)
