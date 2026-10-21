"""La libreta de caja: entradas y salidas de plata anotadas a mano.

Devuelve diccionarios (no objetos ORM) para poder pasarlos entre hilos, igual
que el resto de controllers.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import func

from database.db import SessionLocal
from models.abono_cliente import AbonoCliente
from models.apunte_caja import ApunteCaja, TipoApunte
from models.deuda import Deuda, EstadoDeuda
from models.devolucion import Devolucion
from models.venta import Venta, VentaDetalle
from utils.numeros import dinero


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
    monto = dinero(monto)
    if monto is None:
        return "El monto tiene que ser un número válido (y no absurdamente grande).", {}
    monto = round(monto, 2)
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
        error, valores = _validar(tipo, monto, concepto, categoria, fecha_iso)
        if error:
            return {"ok": False, "error": error}

        with SessionLocal() as session:
            apunte = session.get(ApunteCaja, apunte_id)
            if apunte is None:
                return {"ok": False, "error": "Ese apunte ya no existe."}
            for campo, valor in valores.items():
                setattr(apunte, campo, valor)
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

    def conciliacion(self, desde_iso: str | None = None, hasta_iso: str | None = None) -> dict:
        """Cada cifra de dinero por separado, para comparar con la libreta SIN mezclarla.

        El rango es [desde, hasta): una venta a las 00:00:00 cuenta en el dia que empieza,
        no en el que termina. Sin limites, todo el historial. La libreta es manual y no se
        alimenta sola (ver docs/caja.md): aqui se muestra aparte de lo que sale de las
        ventas, los abonos y las devoluciones.

        Siempre se cumple: facturado - devuelto = cobrado_al_vender + abonos - reembolsos
        + pendiente_total (el pendiente es el de hoy, no el del rango)."""
        desde = datetime.fromisoformat(desde_iso) if desde_iso else None
        hasta = datetime.fromisoformat(hasta_iso) if hasta_iso else None

        def en_rango(consulta, columna):
            if desde is not None:
                consulta = consulta.filter(columna >= desde)
            if hasta is not None:
                consulta = consulta.filter(columna < hasta)
            return consulta

        def n(valor) -> float:
            return round(float(valor or 0.0), 2)

        with SessionLocal() as session:
            facturado = en_rango(
                session.query(func.sum(VentaDetalle.cantidad * VentaDetalle.precio_unitario))
                .join(Venta, Venta.id == VentaDetalle.venta_id), Venta.fecha).scalar()
            efectivo, electronico = en_rango(
                session.query(func.sum(Venta.monto_efectivo), func.sum(Venta.monto_electronico)),
                Venta.fecha).one()
            abonos = en_rango(session.query(func.sum(AbonoCliente.monto)), AbonoCliente.fecha).scalar()
            devuelto, reembolsos = en_rango(
                session.query(func.sum(Devolucion.valor), func.sum(Devolucion.reembolso)),
                Devolucion.fecha).one()
            pendiente = sum(
                d.monto_pendiente for d in session.query(Deuda).filter(Deuda.estado == EstadoDeuda.PENDIENTE)
                if d.monto_pendiente > 0.01)
            libreta = {}
            for tipo in (TipoApunte.ENTRA, TipoApunte.SALE):
                libreta[tipo.value] = n(en_rango(
                    session.query(func.sum(ApunteCaja.monto)).filter(ApunteCaja.tipo == tipo),
                    ApunteCaja.fecha).scalar())

            cobrado = {"efectivo": n(efectivo), "electronico": n(electronico),
                       "total": n(n(efectivo) + n(electronico))}
            return {
                "desde": desde_iso, "hasta": hasta_iso,
                "facturado": n(facturado),
                "devuelto": n(devuelto),
                "cobrado_al_vender": cobrado,
                "abonos": n(abonos),
                "reembolsos": n(reembolsos),
                "recibido_neto": n(cobrado["total"] + n(abonos) - n(reembolsos)),
                "pendiente_total": n(pendiente),
                "libreta": {**libreta, "saldo": n(libreta["entra"] - libreta["sale"])},
            }
