import logging
from datetime import datetime

from database.db import SessionLocal
from models.historial import HistorialAccion, TipoAccionHistorial

LIMITE_FILAS = 1000

log = logging.getLogger("dm.historial")


class HistorialController:
    def registrar(self, tipo: TipoAccionHistorial, descripcion: str, involucrados: str) -> None:
        """Uso interno: otros controllers llaman esto justo despues de confirmar su propia accion.

        Nunca lanza: el historial es una bitacora y la accion que cuenta YA esta
        guardada. Si esto fallara hacia afuera, la pantalla diria "no se pudo" de
        una venta o un abono que si quedo registrado, y repetirlo lo duplicaria."""
        try:
            with SessionLocal() as session:
                session.add(
                    HistorialAccion(
                        fecha=datetime.now(),
                        tipo=tipo,
                        descripcion=descripcion,
                        involucrados=involucrados,
                    )
                )
                session.commit()
        except Exception:  # noqa: BLE001
            log.exception("No se pudo escribir en el historial: %s", descripcion)

    def listar(self) -> list[dict]:
        with SessionLocal() as session:
            filas = (
                session.query(HistorialAccion)
                .order_by(HistorialAccion.fecha.desc())
                .limit(LIMITE_FILAS)
                .all()
            )
            return [
                {
                    "id": h.id,
                    "fecha_iso": h.fecha.isoformat(),
                    "fecha": h.fecha.strftime("%d/%m/%Y %H:%M"),
                    "tipo": h.tipo.value,
                    "descripcion": h.descripcion,
                    "involucrados": h.involucrados,
                }
                for h in filas
            ]
