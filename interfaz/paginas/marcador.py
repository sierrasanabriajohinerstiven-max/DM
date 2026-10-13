"""Página provisional de la Fase 1.

Todavía no hace el trabajo del apartado, pero SÍ prueba la tubería completa:
llama a un controller de verdad en segundo plano y muestra el dato que vuelve.
Si esto carga, es que la app nueva abre la base real (2.600 productos) sin
congelarse y sin parpadeo.

En la Fase 3 cada apartado reemplaza su marcador por su pantalla real.
"""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout

from interfaz.paginas.base import PaginaBase
from interfaz.servicio_datos import ServicioDatos


class PaginaMarcador(PaginaBase):
    def __init__(
        self,
        servicio: ServicioDatos,
        *,
        titulo: str,
        proposito: str,
        consulta: Callable[[], object] | None = None,
        describir: Callable[[object], str] | None = None,
    ):
        self.titulo = titulo
        self.proposito = proposito
        super().__init__(servicio)

        self._consulta = consulta
        self._describir = describir or (lambda x: str(x))

        tarjeta = QFrame()
        tarjeta.setObjectName("tarjeta")
        caja = QVBoxLayout(tarjeta)
        caja.setContentsMargins(24, 24, 24, 24)
        caja.setSpacing(8)

        self._dato = QLabel("Cargando…")
        self._dato.setObjectName("cifra")
        caja.addWidget(self._dato)

        nota = QLabel("Esta pantalla está en construcción. La lógica de este "
                      "apartado ya existe y no cambia; falta ponerle la cara nueva.")
        nota.setObjectName("ayuda")
        nota.setWordWrap(True)
        caja.addWidget(nota)

        self.agregar(tarjeta)
        self.contenido.addStretch(1)

    def refrescar(self) -> None:
        if self._consulta is None:
            self._dato.setText("Listo")
            return
        self._dato.setText("Cargando…")
        self.servicio.ejecutar(
            self._consulta,
            al_terminar=self._mostrar,
            al_fallar=lambda msg: self._dato.setText(msg),
        )

    def _mostrar(self, resultado: object) -> None:
        self._dato.setText(self._describir(resultado))
