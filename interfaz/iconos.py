"""Iconos de línea, dibujados a mano (no emojis).

Cada uno es un trazo simple sobre una caja de 24×24. Se rinden del color que se
pida y a cualquier tamaño, sin depender de la fuente de emojis del sistema.
"""

from __future__ import annotations

from PySide6.QtCore import QByteArray, Qt, QSize
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

# Trazos (el contenido de un <svg viewBox="0 0 24 24">). Estilo: sin relleno,
# trazo de 1.8, esquinas redondeadas.
_TRAZOS = {
    "inicio":        "<path d='M3 11.5 12 4l9 7.5'/><path d='M5.5 10V20h13V10'/>",
    "vender":        "<circle cx='9' cy='20' r='1.2'/><circle cx='17' cy='20' r='1.2'/>"
                     "<path d='M3 4h2l2.4 12h11L21 8H6'/>",
    "inventario":    "<path d='M21 8 12 4 3 8l9 4 9-4z'/><path d='M3 8v8l9 4 9-4V8'/>"
                     "<path d='M12 12v8'/>",
    "clientes":      "<circle cx='9' cy='8' r='3.4'/>"
                     "<path d='M3 20v-1.5A4.5 4.5 0 0 1 7.5 14h3A4.5 4.5 0 0 1 15 18.5V20'/>"
                     "<path d='M16 5.2a3.4 3.4 0 0 1 0 6.6'/><path d='M18 14a4.5 4.5 0 0 1 3 4.5V20'/>",
    "fiado":         "<path d='M5 4h12a2 2 0 0 1 2 2v14H7a2 2 0 0 1-2-2z'/>"
                     "<path d='M5 18a2 2 0 0 1 2-2h12'/><path d='M9 8h6M9 11h6'/>",
    "facturas":      "<path d='M7 3h10v18l-2.5-1.6L12 21l-2.5-1.6L7 21z'/>"
                     "<path d='M10 8h4M10 12h4'/>",
    "historial":     "<circle cx='12' cy='12' r='8.5'/><path d='M12 7v5l3.5 2'/>",
    "configuracion": "<circle cx='12' cy='12' r='3'/>"
                     "<path d='M12 3v2.5M12 18.5V21M4.2 7l2.1 1.3M17.7 15.7l2.1 1.3"
                     "M4.2 17l2.1-1.3M17.7 8.3l2.1-1.3M3 12h2.5M18.5 12H21'/>",
    "buscar":        "<circle cx='10.5' cy='10.5' r='6.5'/><path d='M20 20l-5-5'/>",
    "mas":           "<path d='M12 5v14M5 12h14'/>",
    "menos":         "<path d='M5 12h14'/>",
    "check":         "<path d='M4 12.5 9.5 18 20 6.5'/>",
    "caja":          "<path d='M3 8.5 12 4l9 4.5v7L12 20l-9-4.5z'/>"
                     "<path d='M3 8.5 12 13l9-4.5M12 13v7'/>",
    "pedidos":       "<path d='M4 5h13l3 4v10H4z'/><path d='M4 9h16'/>"
                     "<path d='M9 13h6'/>",
    "campana":       "<path d='M18 8a6 6 0 0 0-12 0c0 6-2.5 8-2.5 8h17S18 14 18 8z'/>"
                     "<path d='M10.5 20a2 2 0 0 0 3 0'/>",
    "imprimir":      "<path d='M7 8V3h10v5'/>"
                     "<path d='M7 17H5a2 2 0 0 1-2-2v-4a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v4a2 2 0 0 1-2 2h-2'/>"
                     "<path d='M7 14h10v7H7z'/>",
}


def icono(nombre: str, color: str = "#C6D0E4", tam: int = 22) -> QIcon:
    trazos = _TRAZOS.get(nombre, "")
    svg = (
        f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' "
        f"stroke='{color}' stroke-width='1.8' stroke-linecap='round' "
        f"stroke-linejoin='round'>{trazos}</svg>"
    )
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    pm = QPixmap(QSize(tam, tam))
    pm.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pm)
    renderer.render(painter)
    painter.end()
    return QIcon(pm)
