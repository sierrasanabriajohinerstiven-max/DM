"""La libreta de caja: entradas y salidas de plata anotadas a mano.

Devuelve diccionarios (no objetos ORM) para poder pasarlos entre hilos, igual
que el resto de controllers.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import func

from database.db import SessionLocal
from models.apunte_caja import ApunteCaja, TipoApunte


def _a_dict(a: ApunteCaja) -> dict:
    return {
        "id": a.id,
        "fecha": a.fecha.strftime("%d/%m/%Y  %I:%M %p").lower(),
        "fecha_iso": a.fecha.isoformat(),
        "tipo": a.tipo.value,
        "monto": a.monto,
        # con signo, para la columna y el orden
        "monto_con_signo": a.monto if a.tipo == TipoApunte.ENTRA else -a.monto,
        "concepto": a.concepto,
        "categoria": a.categoria or "",
    }


def _validar(tipo, monto, concepto, categoria, fecha_iso) -> tuple[str | None, dict]:
    """(error, valores). Si hay error, valores va vacio. Sirve para registrar y
    para editar: se valida todo antes de tocar la base."""
    try:
        tp = TipoApunte(tipo)
    except ValueError:
        return "El tipo debe ser «entra» o «sale».", {}
    monto = round(float(monto or 0), 2)
    if monto <= 0:
        return "El monto debe ser mayor a cero.", {}
    concepto = (concepto or "").strip()
    if not concepto:
        return "Escribe de qué es (el concepto).", {}

    cuando = datetime.now()
    if fecha_iso:
        try:
            cuando = datetime.fromisoformat(fecha_iso)
        except ValueError:
            return "La fecha no es válida.", {}

    return None, {
        "fecha": cuando, "tipo": tp, "monto": monto, "concepto": concepto,
        "categoria": (categoria or "").strip() or None,
    }


class CajaController:
    def registrar(self, tipo: str, monto: float, concepto: str,
                  categoria: str | None = None, fecha_iso: str | None = None) -> dict:
        error, valores = _validar(tipo, monto, concepto, categoria, fecha_iso)
        if error:
            return {"ok": False, "error": error}

        with SessionLocal() as session:
            apunte = ApunteCaja(**valores)
            session.add(apunte)
            session.commit()
            return {"ok": True, "id": apunte.id}

    def editar(self, apunte_id: int, tipo: str, monto: float, concepto: str,
               categoria: str | None = None, fecha_iso: str | None = None) -> dict:
        base = self.registrar(tipo, monto, concepto, categoria, fecha_iso)
        if not base.get("ok"):
            return base
        with SessionLocal() as session:
            nuevo = session.get(ApunteCaja, base["id"])
            viejo = session.get(ApunteCaja, apunte_id)
            if viejo is None:
                return {"ok": False, "error": "Ese apunte ya no existe."}
            viejo.fecha = nuevo.fecha
            viejo.tipo = nuevo.tipo
            viejo.monto = nuevo.monto
            viejo.concepto = nuevo.concepto
            viejo.categoria = nuevo.categoria
            session.delete(nuevo)
            session.commit()
        return {"ok": True, "id": apunte_id}

    def eliminar(self, apunte_id: int) -> dict:
        with SessionLocal() as session:
            apunte = session.get(ApunteCaja, apunte_id)
            if apunte is None:
                return {"ok": False, "error": "Ese apunte ya no existe."}
            session.delete(apunte)
            session.commit()
        return {"ok": True}

    def listar(self, desde_iso: str | None = None, hasta_iso: str | None = None) -> list[dict]:
        with SessionLocal() as session:
            consulta = session.query(ApunteCaja)
            if desde_iso:
                consulta = consulta.filter(ApunteCaja.fecha >= datetime.fromisoformat(desde_iso))
            if hasta_iso:
                consulta = consulta.filter(ApunteCaja.fecha < datetime.fromisoformat(hasta_iso))
            filas = consulta.order_by(ApunteCaja.fecha.desc(), ApunteCaja.id.desc()).all()
            return [_a_dict(a) for a in filas]

    def resumen(self) -> dict:
        """Saldo total (todo lo que entró menos todo lo que salió) y el
        movimiento del mes en curso."""
        with SessionLocal() as session:
            def suma(tipo: TipoApunte, desde: date | None = None) -> float:
                q = session.query(func.coalesce(func.sum(ApunteCaja.monto), 0.0)).filter(
                    ApunteCaja.tipo == tipo)
                if desde is not None:
                    q = q.filter(ApunteCaja.fecha >= datetime.combine(desde, datetime.min.time()))
                return round(float(q.scalar() or 0.0), 2)

            hoy = date.today()
            inicio_mes = hoy.replace(day=1)
            entra_total = suma(TipoApunte.ENTRA)
            sale_total = suma(TipoApunte.SALE)
            return {
                "saldo": round(entra_total - sale_total, 2),
                "entra_mes": suma(TipoApunte.ENTRA, inicio_mes),
                "sale_mes": suma(TipoApunte.SALE, inicio_mes),
                "hay_apuntes": session.query(ApunteCaja.id).first() is not None,
            }
