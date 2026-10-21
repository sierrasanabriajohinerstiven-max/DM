"""La libreta de pedidos: recordatorios de compras y de encargos de tiendas.

Devuelve diccionarios (no objetos ORM), igual que el resto de controllers.
"""

from __future__ import annotations

from datetime import date, datetime

from database.db import SessionLocal
from models.pedido import EstadoPedido, Pedido, TipoPedido

_TIPO_ETIQUETA = {
    TipoPedido.NEGOCIO: "Para surtir",
    TipoPedido.TIENDA: "De una tienda",
}


def _cuando_texto(listo: bool, dias: int | None, fecha_texto: str) -> str:
    if listo:
        return "hecho"
    if dias is None:
        return fecha_texto or "sin fecha"
    if dias < 0:
        return f"atrasado {abs(dias)} d"
    if dias == 0:
        return "¡hoy!"
    if dias == 1:
        return "mañana"
    return f"en {dias} días"


def _a_dict(p: Pedido) -> dict:
    dias = None
    if p.fecha_limite and p.estado == EstadoPedido.PENDIENTE:
        dias = (p.fecha_limite - date.today()).days
    listo = p.estado == EstadoPedido.LISTO
    fecha_texto = p.fecha_limite.strftime("%d/%m/%Y") if p.fecha_limite else ""
    return {
        "id": p.id,
        "creado": p.creado.strftime("%d/%m/%Y"),
        "tipo": p.tipo.value,
        "tipo_etiqueta": _TIPO_ETIQUETA.get(p.tipo, p.tipo.value),
        "para_quien": p.para_quien,
        "detalle": p.detalle,
        "estado": p.estado.value,
        "listo": listo,
        "fecha_limite": p.fecha_limite.isoformat() if p.fecha_limite else "",
        "fecha_limite_texto": fecha_texto,
        "dias_para": dias,
        "cuando_texto": _cuando_texto(listo, dias, fecha_texto),
        "notas": p.notas or "",
        "completado": p.completado.strftime("%d/%m/%Y") if p.completado else "",
    }


class PedidoController:
    def crear(self, tipo: str, para_quien: str, detalle: str,
              fecha_limite_iso: str | None = None, notas: str | None = None) -> dict:
        error = self._validar(tipo, para_quien, detalle, fecha_limite_iso)
        if error:
            return {"ok": False, "error": error}
        with SessionLocal() as session:
            pedido = Pedido(
                creado=datetime.now(),
                tipo=TipoPedido(tipo),
                para_quien=para_quien.strip(),
                detalle=detalle.strip(),
                fecha_limite=self._fecha(fecha_limite_iso),
                notas=(notas or "").strip() or None,
            )
            session.add(pedido)
            session.commit()
            return {"ok": True, "id": pedido.id}

    def editar(self, pedido_id: int, tipo: str, para_quien: str, detalle: str,
               fecha_limite_iso: str | None = None, notas: str | None = None) -> dict:
        error = self._validar(tipo, para_quien, detalle, fecha_limite_iso)
        if error:
            return {"ok": False, "error": error}
        with SessionLocal() as session:
            pedido = session.get(Pedido, pedido_id)
            if pedido is None:
                return {"ok": False, "error": "Ese pedido ya no existe."}
            pedido.tipo = TipoPedido(tipo)
            pedido.para_quien = para_quien.strip()
            pedido.detalle = detalle.strip()
            pedido.fecha_limite = self._fecha(fecha_limite_iso)
            pedido.notas = (notas or "").strip() or None
            session.commit()
        return {"ok": True, "id": pedido_id}

    def marcar(self, pedido_id: int, listo: bool) -> dict:
        with SessionLocal() as session:
            pedido = session.get(Pedido, pedido_id)
            if pedido is None:
                return {"ok": False, "error": "Ese pedido ya no existe."}
            pedido.estado = EstadoPedido.LISTO if listo else EstadoPedido.PENDIENTE
            pedido.completado = datetime.now() if listo else None
            session.commit()
        return {"ok": True}

    def eliminar(self, pedido_id: int) -> dict:
        with SessionLocal() as session:
            pedido = session.get(Pedido, pedido_id)
            if pedido is None:
                return {"ok": False, "error": "Ese pedido ya no existe."}
            session.delete(pedido)
            session.commit()
        return {"ok": True}

    def listar(self, estado: str | None = None, tipo: str | None = None) -> list[dict]:
        with SessionLocal() as session:
            consulta = session.query(Pedido)
            if estado:
                consulta = consulta.filter(Pedido.estado == EstadoPedido(estado))
            if tipo:
                consulta = consulta.filter(Pedido.tipo == TipoPedido(tipo))
            # pendientes primero, y dentro de esos los de fecha más próxima
            filas = consulta.order_by(
                Pedido.estado, Pedido.fecha_limite.is_(None), Pedido.fecha_limite,
                Pedido.creado.desc(),
            ).all()
            return [_a_dict(p) for p in filas]

    def obtener(self, pedido_id: int) -> dict | None:
        with SessionLocal() as session:
            p = session.get(Pedido, pedido_id)
            return _a_dict(p) if p else None

    def resumen(self) -> dict:
        with SessionLocal() as session:
            pendientes = (
                session.query(Pedido)
                .filter(Pedido.estado == EstadoPedido.PENDIENTE)
                .all()
            )
            hoy = date.today()
            urgentes = sum(
                1 for p in pendientes
                if p.fecha_limite and (p.fecha_limite - hoy).days <= 1
            )
            return {"pendientes": len(pendientes), "urgentes": urgentes}

    # ------------------------------------------------------------------ internos

    @staticmethod
    def _validar(tipo: str, para_quien: str, detalle: str,
                 fecha_limite_iso: str | None = None) -> str | None:
        try:
            TipoPedido(tipo)
        except ValueError:
            return "El tipo de pedido no es válido."
        if not (para_quien or "").strip():
            return "Escribe a quién es el pedido (el proveedor o la tienda)."
        if not (detalle or "").strip():
            return "Escribe qué lleva el pedido."
        # Una fecha que no se entiende NO se descarta en silencio: el pedido se guardaba sin
        # fecha y, al editar, se borraba la que ya tenia.
        if fecha_limite_iso and PedidoController._fecha(fecha_limite_iso) is None:
            return "La fecha límite no es válida."
        return None

    @staticmethod
    def _fecha(iso: str | None) -> date | None:
        if not iso:
            return None
        try:
            return date.fromisoformat(iso)
        except ValueError:
            return None
