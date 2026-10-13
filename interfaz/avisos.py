"""Qué necesita tu atención, en un solo sitio.

`recolectar()` corre en un hilo y devuelve una lista de avisos. La usan la
campana de la barra lateral y el panel "Necesita tu atención" de Inicio, para
que digan siempre lo mismo.

Cada aviso: {clave, tipo, texto, accion, ir_a}
  tipo:  'peligro' | 'aviso' | 'info'
"""

from __future__ import annotations

from datetime import date, timedelta


def recolectar() -> list[dict]:
    from controllers.configuracion_controller import dias_plazo_fiado
    from controllers.dashboard_controller import DashboardController
    from controllers.deuda_controller import DeudaController
    from database.db import SessionLocal
    from models.deuda import Deuda, EstadoDeuda
    from utils.bloqueo_clientes import clientes_bloqueados

    avisos: list[dict] = []
    dc = DashboardController()

    # 1) clientes bloqueados por mora
    with SessionLocal() as session:
        plazo = dias_plazo_fiado(session)
        bloqueados = clientes_bloqueados(session, plazo)

        # 2) deudas que vencen dentro de 3 días (aún no vencidas)
        limite_venc = date.today() - timedelta(days=plazo)
        pronto_desde = limite_venc
        pronto_hasta = limite_venc + timedelta(days=3)
        por_vencer = (
            session.query(Deuda)
            .filter(Deuda.estado == EstadoDeuda.PENDIENTE,
                    Deuda.fecha >= pronto_desde, Deuda.fecha < pronto_hasta)
            .all()
        )
        clientes_por_vencer = {d.cliente_id for d in por_vencer if d.monto_pendiente > 0.01}
        clientes_por_vencer -= bloqueados

    if bloqueados:
        n = len(bloqueados)
        avisos.append({
            "clave": "mora",
            "tipo": "peligro",
            "texto": (f"{n} cliente con plazo vencido — no se le puede fiar hasta que abone."
                      if n == 1 else
                      f"{n} clientes con plazo vencido — no se les puede fiar hasta que abonen."),
            "accion": "Ir a Fiado",
            "ir_a": "fiado",
        })
    if clientes_por_vencer:
        n = len(clientes_por_vencer)
        avisos.append({
            "clave": "por_vencer",
            "tipo": "aviso",
            "texto": (f"{n} cliente con un fiado que vence esta semana."
                      if n == 1 else f"{n} clientes con fiados que vencen esta semana."),
            "accion": "Ir a Fiado",
            "ir_a": "fiado",
        })

    # 3) productos por debajo del mínimo (respeta silenciar/leído)
    bajo_stock = dc.productos_bajo_stock()
    for p in bajo_stock:
        avisos.append({
            "clave": f"stock-{p['producto_id']}",
            "tipo": "aviso" if p.get("leida") else "peligro",
            "texto": f"«{p['nombre']}» está por acabarse — quedan {p['stock_actual']:g}.",
            "accion": "Ver en Inventario",
            "ir_a": "inventario",
        })

    # 4) pedidos pendientes con fecha para hoy/mañana (o ya atrasados)
    from controllers.pedido_controller import PedidoController

    for pe in PedidoController().listar("pendiente"):
        d = pe.get("dias_para")
        if d is None or d > 1:
            continue
        cuando = ("está atrasado" if d < 0 else
                  "es para hoy" if d == 0 else "es para mañana")
        avisos.append({
            "clave": f"pedido-{pe['id']}",
            "tipo": "peligro" if d <= 0 else "aviso",
            "texto": f"El pedido de «{pe['para_quien']}» {cuando}.",
            "accion": "Ver en Pedidos",
            "ir_a": "pedidos",
        })

    return avisos
