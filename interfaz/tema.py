"""El color y la tipografía de toda la aplicación, en un solo sitio.

CÓMO CAMBIAR LOS COLORES DE MARCA
--------------------------------
Todo sale de las constantes de `PALETA_MARCA` de aquí abajo. Cambiarlas y volver
a abrir la app cambia botones, barra lateral, enlaces y resaltados en todas las
pantallas. El resto de la paleta (fondos, texto) casi nunca hace falta tocarla.

Los colores salen del logo nuevo ("DM", en `..\\DM\\logo.png`): azul eléctrico
sobre fondo casi negro. El tema es OSCURO, a juego con el logo.

PRINCIPIOS (del plan, §8.1)
--------------------------
- Fondo de un solo color, quieto. Cero animación de adorno.
- El color de marca SOLO para lo que se puede tocar; lo demás en grises.
- Texto grande y con buen contraste. Mucho aire.
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPainter, QPalette, QPen, QPolygonF
from PySide6.QtWidgets import QApplication, QProxyStyle, QStyle, QStyleFactory


# ─────────────────────────────────────────────────────────────────────────────
# PALETA DE MARCA  ·  del logo DM
# ─────────────────────────────────────────────────────────────────────────────

#: Azul de acción: botones principales y resaltado de lo activo. Es el azul del
#: logo, aclarado para que lea bien sobre fondo oscuro y con texto blanco encima.
MARCA = "#2E7DFF"

#: Un punto más brillante: hover (sobre oscuro, "encender" es aclarar).
MARCA_CLARA = "#4C93FF"

#: Un punto más apagado: "presionado".
MARCA_PRESION = "#1F63E0"

#: Tinte azul muy oscuro: fondo de una fila seleccionada, de un aviso suave.
MARCA_SUAVE = "#15294B"

#: Azul casi negro del fondo del logo. Barra de título de Windows y barra lateral.
MARCA_OSCURA = "#0A1020"

#: Cian del brillo del logo. Solo detalles finos (una línea de acento). No texto.
MARCA_BRILLO = "#37B6FF"

PALETA_MARCA = (MARCA, MARCA_CLARA, MARCA_PRESION, MARCA_SUAVE, MARCA_OSCURA)


# ─────────────────────────────────────────────────────────────────────────────
# BASE  ·  tema oscuro
# ─────────────────────────────────────────────────────────────────────────────

FONDO = "#0F1522"          # el lienzo de la app
SUPERFICIE = "#18202F"     # tarjetas, tablas, campos
SUPERFICIE_2 = "#1E2839"   # filas alternas, cabeceras de tabla, hover
BORDE = "#2A3446"          # líneas divisorias
BORDE_FUERTE = "#3C4A63"   # contorno de un campo, de un botón

TEXTO = "#EAEEF6"          # texto principal
TEXTO_SUAVE = "#9BA6BC"    # etiquetas, ayudas, datos secundarios
TEXTO_TENUE = "#697488"    # placeholders, marcas de agua

# Estados. Se usan en cifras, chips y mensajes; nunca como color de adorno.
EXITO = "#3FD180"
ADVERTENCIA = "#F5B942"
PELIGRO = "#F26D6D"

# Fondo tenue para los chips (el color va como texto encima).
EXITO_FONDO = "#12331F"
ADVERTENCIA_FONDO = "#392B12"
PELIGRO_FONDO = "#3A1A1A"

# Semáforo de la cartera (mismos cortes que `deuda_controller._estado_plazo`).
SEMAFORO = {
    "vencida": "#F26D6D",
    "rojo": "#F87171",
    "naranja": "#F5A742",
    "verde": "#3FD180",
}

# Barra lateral: aún más oscura que el lienzo, el logo se apoya ahí.
LATERAL_FONDO = MARCA_OSCURA
LATERAL_TEXTO = "#AEBAD1"
LATERAL_TEXTO_ACTIVO = "#FFFFFF"
LATERAL_ACTIVO_FONDO = "#14213D"
LATERAL_TEXTO_TENUE = "#5E6A82"


# ─────────────────────────────────────────────────────────────────────────────
# Tipografía
# ─────────────────────────────────────────────────────────────────────────────

# «Segoe UI Variable» es la fuente de Windows 11, la más parecida a la de Mac; si no está, la de siempre.
FUENTES = ["Segoe UI Variable Text", "Segoe UI", "Inter", "Roboto", "Arial", "sans-serif"]

TAMANO_BASE = 11        # pt
TAMANO_TITULO = 20      # pt
TAMANO_CIFRA = 30       # pt  (las tarjetas de Inicio)
TAMANO_AYUDA = 10       # pt  (el texto de ayuda debajo de un campo)


def _familia_disponible() -> str:
    disponibles = set(QFontDatabase.families())
    for familia in FUENTES:
        if familia in disponibles:
            return familia
    return FUENTES[0]


def fuente(tamano: int = TAMANO_BASE, *, negrita: bool = False) -> QFont:
    f = QFont(_familia_disponible(), tamano)
    f.setBold(negrita)
    return f


# ─────────────────────────────────────────────────────────────────────────────
# Aplicar
# ─────────────────────────────────────────────────────────────────────────────

def _qcolor(hex_o_nombre: str) -> QColor:
    return QColor(hex_o_nombre)


def _palette() -> QPalette:
    """QPalette oscura y coherente: sin esto, algunos widgets nativos usan el
    tema del sistema y quedan a contramano del resto de la app."""
    p = QPalette()
    p.setColor(QPalette.ColorRole.Window, _qcolor(FONDO))
    p.setColor(QPalette.ColorRole.WindowText, _qcolor(TEXTO))
    p.setColor(QPalette.ColorRole.Base, _qcolor(SUPERFICIE))
    p.setColor(QPalette.ColorRole.AlternateBase, _qcolor(SUPERFICIE_2))
    p.setColor(QPalette.ColorRole.Text, _qcolor(TEXTO))
    p.setColor(QPalette.ColorRole.Button, _qcolor(SUPERFICIE))
    p.setColor(QPalette.ColorRole.ButtonText, _qcolor(TEXTO))
    p.setColor(QPalette.ColorRole.ToolTipBase, _qcolor(SUPERFICIE_2))
    p.setColor(QPalette.ColorRole.ToolTipText, _qcolor(TEXTO))
    p.setColor(QPalette.ColorRole.Highlight, _qcolor(MARCA))
    p.setColor(QPalette.ColorRole.HighlightedText, _qcolor("#FFFFFF"))
    p.setColor(QPalette.ColorRole.PlaceholderText, _qcolor(TEXTO_TENUE))
    p.setColor(QPalette.ColorRole.Link, _qcolor(MARCA_CLARA))
    gris = _qcolor(TEXTO_TENUE)
    for grupo in (QPalette.ColorGroup.Disabled,):
        p.setColor(grupo, QPalette.ColorRole.Text, gris)
        p.setColor(grupo, QPalette.ColorRole.ButtonText, gris)
        p.setColor(grupo, QPalette.ColorRole.WindowText, gris)
    return p


def _degradado(arriba: str, abajo: str) -> str:
    """Un degradado vertical muy suave: da relieve sin recargar (el estilo de los botones de Mac)."""
    return f"qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {arriba}, stop:1 {abajo})"


def qss() -> str:
    """Hoja de estilo de toda la app. Un solo bloque, sin animaciones.

    Se apoya en `objectName` para lo específico: un botón con
    `setObjectName("primario")` sale azul; el resto salen neutros.
    """
    b = TAMANO_BASE
    return f"""
    QWidget {{
        color: {TEXTO};
        font-family: "{_familia_disponible()}";
        font-size: {b}pt;
    }}
    QMainWindow, QDialog, #lienzo {{ background: {FONDO}; }}
    QLabel {{ background: transparent; }}

    /* ---- Texto con función ---- */
    QLabel#titulo    {{ font-size: {TAMANO_TITULO}pt; font-weight: 600; }}
    QLabel#subtitulo {{ color: {TEXTO_SUAVE}; }}
    QLabel#ayuda     {{ color: {TEXTO_SUAVE}; font-size: {TAMANO_AYUDA}pt; }}
    QLabel#cifra     {{ font-size: {TAMANO_CIFRA}pt; font-weight: 700; }}
    QLabel#seccionTitulo {{ font-size: {b + 1}pt; font-weight: 600; }}

    /* ---- Botones ---- */
    QPushButton {{
        background: {_degradado(SUPERFICIE_2, SUPERFICIE)};
        border: 1px solid {BORDE_FUERTE};
        border-radius: 10px;
        padding: 9px 18px;
        min-height: 18px;
    }}
    QPushButton:hover   {{ border-color: {TEXTO_TENUE}; background: {_degradado("#26324A", SUPERFICIE_2)}; }}
    QPushButton:pressed {{ background: {FONDO}; }}
    QPushButton:disabled{{ color: {TEXTO_TENUE}; border-color: {BORDE}; background: {FONDO}; }}
    QPushButton:checked {{ background: {MARCA_SUAVE}; border-color: {MARCA}; color: {MARCA_CLARA}; }}

    QPushButton#primario {{
        background: {_degradado(MARCA_CLARA, MARCA)}; border: 1px solid {MARCA}; color: #FFFFFF; font-weight: 600;
    }}
    QPushButton#primario:hover   {{ background: {_degradado("#6AA8FF", MARCA_CLARA)}; border-color: {MARCA_CLARA}; }}
    QPushButton#primario:pressed {{ background: {MARCA_PRESION}; border-color: {MARCA_PRESION}; }}
    QPushButton#primario:disabled{{ background: {BORDE_FUERTE}; border-color: {BORDE_FUERTE}; color: {TEXTO_TENUE}; }}

    QPushButton#botonGrande {{
        background: {_degradado(MARCA_CLARA, MARCA)}; border: 1px solid {MARCA}; color: #FFFFFF;
        font-size: {b + 5}pt; font-weight: 700; letter-spacing: 3px; border-radius: 16px;
    }}
    QPushButton#botonGrande:hover   {{ background: {_degradado("#6AA8FF", MARCA_CLARA)}; border-color: {MARCA_CLARA}; }}
    QPushButton#botonGrande:pressed {{ background: {MARCA_PRESION}; }}

    QPushButton#peligro {{ color: {PELIGRO}; }}
    QPushButton#peligro:hover {{ border-color: {PELIGRO}; background: {PELIGRO_FONDO}; }}

    QPushButton#quitarFila {{
        padding: 0px; border-radius: 6px; color: {TEXTO_SUAVE}; font-size: 15pt;
        border: 1px solid {BORDE}; background: {SUPERFICIE};
    }}
    QPushButton#quitarFila:hover {{ color: {PELIGRO}; border-color: {PELIGRO}; background: {PELIGRO_FONDO}; }}

    QPushButton#enlace {{
        background: transparent; border: none; color: {MARCA_CLARA};
        padding: 4px 6px; text-decoration: none; font-weight: 600;
    }}
    QPushButton#enlace:hover {{ color: {MARCA_BRILLO}; background: transparent; text-decoration: underline; }}

    /* ---- Campos ---- */
    QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit, QPlainTextEdit, QTextEdit {{
        background: {SUPERFICIE};
        border: 1px solid {BORDE_FUERTE};
        border-radius: 10px;
        padding: 9px 12px;
        selection-background-color: {MARCA};
        selection-color: #FFFFFF;
    }}
    QLineEdit:hover, QComboBox:hover, QSpinBox:hover, QDoubleSpinBox:hover, QDateEdit:hover {{
        border-color: {TEXTO_TENUE};
    }}
    QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus,
    QDateEdit:focus, QPlainTextEdit:focus, QTextEdit:focus {{
        border-color: {MARCA};
        background: {SUPERFICIE_2};
    }}
    QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled {{ background: {FONDO}; color: {TEXTO_TENUE}; }}
    QComboBox::drop-down {{ border: none; width: 24px; }}
    QDateEdit::drop-down {{ border: none; width: 20px; }}
    QComboBox QAbstractItemView {{
        background: {SUPERFICIE_2};
        border: 1px solid {BORDE_FUERTE};
        border-radius: 8px;
        padding: 4px;
        selection-background-color: {MARCA};
        selection-color: #FFFFFF;
        outline: none;
    }}
    QComboBox QAbstractItemView::item {{ padding: 7px 10px; border-radius: 5px; min-height: 20px; }}
    QSpinBox::up-button, QDoubleSpinBox::up-button,
    QSpinBox::down-button, QDoubleSpinBox::down-button {{ width: 18px; border: none; background: transparent; }}

    /* ---- Botones −/+ de cantidad (Vender) ---- */
    QPushButton#stepper {{
        background: {SUPERFICIE_2};
        border: 1px solid {BORDE_FUERTE};
        border-radius: 6px;
        padding: 0;
        min-height: 0;
        font-size: 15pt;
        font-weight: 700;
        color: {TEXTO};
    }}
    QPushButton#stepper:hover {{ background: {MARCA}; border-color: {MARCA}; color: #FFFFFF; }}
    QPushButton#stepper:pressed {{ background: {MARCA_PRESION}; }}
    QSpinBox#cantidadVenta {{
        border: 1px solid {BORDE_FUERTE};
        border-radius: 6px;
        padding: 0;
        background: {SUPERFICIE};
        font-size: 11pt;
        font-weight: 600;
    }}

    /* ---- Calendario (del QDateEdit) — estilo limpio tipo iOS/Material ---- */
    QCalendarWidget {{
        background: {SUPERFICIE};
        border: 1px solid {BORDE_FUERTE};
        border-radius: 14px;
    }}
    QCalendarWidget QWidget {{ alternate-background-color: {SUPERFICIE}; }}
    QCalendarWidget QToolButton {{
        color: {TEXTO}; background: transparent; border: none;
        border-radius: 8px;
        padding: 6px 12px; font-size: 11pt; font-weight: 700;
    }}
    QCalendarWidget QToolButton:hover {{ background: {MARCA_SUAVE}; color: {MARCA_CLARA}; }}
    QCalendarWidget QToolButton::menu-indicator {{ image: none; }}
    QCalendarWidget QMenu {{
        background: {SUPERFICIE_2}; border: 1px solid {BORDE_FUERTE}; border-radius: 10px;
    }}
    QCalendarWidget #qt_calendar_navigationbar {{
        background: {SUPERFICIE};
        border-bottom: 1px solid {BORDE};
        border-top-left-radius: 14px; border-top-right-radius: 14px;
        min-height: 48px;
    }}
    QCalendarWidget #qt_calendar_prevmonth, QCalendarWidget #qt_calendar_nextmonth {{
        background: transparent; border: none; border-radius: 16px;
        min-width: 32px; min-height: 32px; max-width: 32px; max-height: 32px;
    }}
    QCalendarWidget #qt_calendar_prevmonth:hover, QCalendarWidget #qt_calendar_nextmonth:hover {{
        background: {MARCA_SUAVE};
    }}
    QCalendarWidget QSpinBox {{ background: {SUPERFICIE}; color: {TEXTO}; border: none; }}
    QCalendarWidget QTableView {{
        background: {SUPERFICIE}; border: none; gridline-color: transparent;
    }}
    QCalendarWidget QHeaderView::section {{
        background: {SUPERFICIE}; color: {TEXTO_TENUE}; border: none;
        padding: 10px 0 6px 0; font-size: 9pt; font-weight: 700;
    }}
    QCalendarWidget QAbstractItemView {{
        background: {SUPERFICIE}; color: {TEXTO}; outline: none;
        selection-background-color: transparent; selection-color: {TEXTO};
        font-size: 10pt;
    }}
    QCalendarWidget QAbstractItemView:disabled {{ color: {TEXTO_TENUE}; }}

    /* ---- Tablas y listas ---- */
    QTableView, QTreeView, QListView, QListWidget {{
        background: {SUPERFICIE};
        border: 1px solid {BORDE};
        border-radius: 14px;
        gridline-color: transparent;
        selection-background-color: {MARCA_SUAVE};
        selection-color: {TEXTO};
        alternate-background-color: {SUPERFICIE};
        outline: none;
    }}
    QTableView::item, QTreeView::item {{
        padding: 9px 10px; border-bottom: 1px solid {BORDE};
    }}
    QTableView::item:hover, QTreeView::item:hover {{ background: {SUPERFICIE_2}; }}
    QTableView::item:selected, QTreeView::item:selected {{
        background: {MARCA_SUAVE}; color: {TEXTO};
    }}
    QListView::item, QListWidget::item {{
        padding: 10px 12px; border-radius: 7px; margin: 1px 4px;
    }}
    QListView::item:hover, QListWidget::item:hover {{ background: {SUPERFICIE_2}; }}
    QListView::item:selected, QListWidget::item:selected {{
        background: {MARCA_SUAVE}; color: {TEXTO};
    }}
    QHeaderView::section {{
        background: {SUPERFICIE};
        color: {TEXTO_TENUE};
        border: none;
        border-bottom: 1px solid {BORDE_FUERTE};
        padding: 10px 10px;
        font-size: {TAMANO_AYUDA}pt;
        font-weight: 700;
    }}
    QHeaderView::section:first {{ border-top-left-radius: 14px; }}
    QHeaderView::section:last  {{ border-top-right-radius: 14px; }}
    QTableCornerButton::section {{ background: {SUPERFICIE}; border: none; }}

    /* ---- Tarjetas / paneles ---- */
    QFrame#tarjeta, QFrame#tarjetaLink {{
        background: {_degradado("#1C2535", SUPERFICIE)};
        border: 1px solid {BORDE};
        border-radius: 16px;
    }}
    QFrame#tarjetaLink:hover {{ border-color: {MARCA}; background: {SUPERFICIE_2}; }}

    /* Barra de acciones de la fila elegida (aparece bajo la tabla). */
    QFrame#barraAcciones {{
        background: {SUPERFICIE_2};
        border: 1px solid {BORDE_FUERTE};
        border-radius: 14px;
    }}
    QFrame#zonaPeligro {{
        background: {PELIGRO_FONDO};
        border: 1px solid {PELIGRO};
        border-radius: 16px;
    }}

    /* ---- Barra lateral ---- */
    #barraLateral {{ background: {LATERAL_FONDO}; border-right: 1px solid {BORDE}; }}
    QPushButton#navItem {{
        background: transparent;
        border: none;
        border-radius: 12px;
        outline: none;
        color: {LATERAL_TEXTO};
        text-align: left;
        padding: 13px 16px;
        margin: 2px 12px;
        font-size: {b + 1}pt;
    }}
    QPushButton#navItem:hover {{ background: {LATERAL_ACTIVO_FONDO}; color: {LATERAL_TEXTO_ACTIVO}; }}
    QPushButton#navItem:checked {{
        background: {_degradado(MARCA_CLARA, MARCA)};
        color: #FFFFFF;
        font-weight: 600;
    }}
    QLabel#marca {{
        color: #FFFFFF; font-size: {TAMANO_TITULO + 4}pt; font-weight: 800; letter-spacing: 4px;
    }}

    /* Campana de avisos */
    QLabel#badge {{
        background: {ADVERTENCIA}; color: {MARCA_OSCURA};
        border-radius: 11px; font-size: 9pt; font-weight: 800;
    }}
    QLabel#badge[grave="true"] {{ background: {PELIGRO}; color: #FFFFFF; }}
    QFrame#panelAvisos {{
        background: {SUPERFICIE}; border: 1px solid {BORDE_FUERTE}; border-radius: 16px;
    }}

    /* ---- Chips de estado (píldoras) ---- */
    QLabel#chipExito       {{ background: {EXITO_FONDO};       color: {EXITO};       border-radius: 11px; padding: 4px 12px; font-weight: 600; }}
    QLabel#chipAdvertencia {{ background: {ADVERTENCIA_FONDO}; color: {ADVERTENCIA}; border-radius: 11px; padding: 4px 12px; font-weight: 600; }}
    QLabel#chipPeligro     {{ background: {PELIGRO_FONDO};     color: {PELIGRO};     border-radius: 11px; padding: 4px 12px; font-weight: 600; }}

    /* ---- Barras de desplazamiento ---- */
    QScrollBar:vertical {{ background: transparent; width: 10px; margin: 4px 2px; }}
    QScrollBar::handle:vertical {{ background: {BORDE_FUERTE}; border-radius: 4px; min-height: 40px; }}
    QScrollBar::handle:vertical:hover {{ background: {TEXTO_TENUE}; }}
    QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px 4px; }}
    QScrollBar::handle:horizontal {{ background: {BORDE_FUERTE}; border-radius: 4px; min-width: 40px; }}
    QScrollBar::handle:horizontal:hover {{ background: {TEXTO_TENUE}; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; background: none; border: none; }}
    QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}

    QToolTip {{
        background: {SUPERFICIE_2}; color: {TEXTO};
        border: 1px solid {BORDE_FUERTE}; padding: 6px 9px; border-radius: 6px;
    }}

    QCheckBox {{ spacing: 9px; }}
    QCheckBox::indicator {{
        width: 18px; height: 18px; border: 1px solid {BORDE_FUERTE};
        border-radius: 5px; background: {SUPERFICIE};
    }}
    QCheckBox::indicator:hover {{ border-color: {MARCA}; }}
    QCheckBox::indicator:checked {{ background: {MARCA}; border-color: {MARCA}; image: none; }}

    QProgressDialog {{ background: {SUPERFICIE}; }}
    QProgressBar {{
        border: 1px solid {BORDE_FUERTE}; border-radius: 6px; background: {FONDO};
        text-align: center; min-height: 16px;
    }}
    QProgressBar::chunk {{ background: {MARCA}; border-radius: 5px; }}
    """ + _estilos_mensaje()


def _estilos_mensaje() -> str:
    from interfaz.dialogos.mensaje import estilos        # aquí y no arriba: ese módulo importa este
    return estilos()


class _EstiloFlechas(QProxyStyle):
    """Reemplaza el triángulo sólido y anticuado que dibuja Fusion (en el
    desplegable de los combos, las flechitas de menú, etc.) por un chevron
    fino — el mismo lenguaje visual que ya usan los botones del calendario."""

    _DIRECCIONES = {
        QStyle.PrimitiveElement.PE_IndicatorArrowDown: (0, 1),
        QStyle.PrimitiveElement.PE_IndicatorArrowUp: (0, -1),
        QStyle.PrimitiveElement.PE_IndicatorArrowLeft: (-1, 0),
        QStyle.PrimitiveElement.PE_IndicatorArrowRight: (1, 0),
    }

    def drawPrimitive(self, elemento, opcion, painter, widget=None) -> None:  # noqa: N802
        eje = self._DIRECCIONES.get(elemento)
        if eje is None:
            super().drawPrimitive(elemento, opcion, painter, widget)
            return

        dx, dy = eje
        r = opcion.rect
        activo = bool(opcion.state & QStyle.StateFlag.State_Enabled)
        lado = min(r.width(), r.height()) * 0.3
        cx, cy = float(r.center().x()), float(r.center().y())

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pluma = QPen(QColor(TEXTO if activo else TEXTO_TENUE))
        pluma.setWidthF(1.6)
        pluma.setCapStyle(Qt.PenCapStyle.RoundCap)
        pluma.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pluma)
        if dy:  # abajo/arriba
            puntos = QPolygonF([
                QPointF(cx - lado, cy - lado * 0.55 * dy),
                QPointF(cx, cy + lado * 0.55 * dy),
                QPointF(cx + lado, cy - lado * 0.55 * dy),
            ])
        else:  # izquierda/derecha
            puntos = QPolygonF([
                QPointF(cx - lado * 0.55 * dx, cy - lado),
                QPointF(cx + lado * 0.55 * dx, cy),
                QPointF(cx - lado * 0.55 * dx, cy + lado),
            ])
        painter.drawPolyline(puntos)
        painter.restore()


def aplicar(app: QApplication) -> None:
    """Deja la QApplication con la paleta, la fuente y la hoja de estilo."""
    # Fusion es la base (predecible en cualquier Windows, ignora el tema del
    # SO); se envuelve en _EstiloFlechas para modernizar solo los triángulos.
    app.setStyle(_EstiloFlechas(QStyleFactory.create("Fusion")))
    app.setPalette(_palette())
    app.setFont(fuente())
    app.setStyleSheet(qss())


def color_barra_titulo_win32() -> int:
    """`MARCA_OSCURA` en el formato COLORREF (0x00BBGGRR) que pide
    `utils/tema_ventana.aplicar_barra_titulo_azul`."""
    c = QColor(MARCA_OSCURA)
    return (c.blue() << 16) | (c.green() << 8) | c.red()
