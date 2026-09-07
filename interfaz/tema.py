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

from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication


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

FUENTES = ["Segoe UI", "Inter", "Roboto", "Arial", "sans-serif"]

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


def qss() -> str:
    """Hoja de estilo de toda la app. Un solo bloque, sin animaciones.

    Se apoya en `objectName` para lo específico: un botón con
    `setObjectName("primario")` sale azul; el resto salen neutros.
    """
    return f"""
    QWidget {{
        color: {TEXTO};
        font-family: "{_familia_disponible()}";
        font-size: {TAMANO_BASE}pt;
    }}
    QMainWindow, QDialog, #lienzo {{ background: {FONDO}; }}

    /* ---- Texto con función ---- */
    QLabel#titulo   {{ font-size: {TAMANO_TITULO}pt; font-weight: 600; }}
    QLabel#subtitulo{{ color: {TEXTO_SUAVE}; }}
    QLabel#ayuda    {{ color: {TEXTO_SUAVE}; font-size: {TAMANO_AYUDA}pt; }}
    QLabel#cifra    {{ font-size: {TAMANO_CIFRA}pt; font-weight: 700; }}

    /* ---- Botones ---- */
    QPushButton {{
        background: {SUPERFICIE};
        border: 1px solid {BORDE_FUERTE};
        border-radius: 8px;
        padding: 8px 16px;
        min-height: 20px;
    }}
    QPushButton:hover   {{ border-color: {MARCA}; background: {SUPERFICIE_2}; }}
    QPushButton:pressed {{ background: {FONDO}; }}
    QPushButton:disabled{{ color: {TEXTO_TENUE}; border-color: {BORDE}; }}
    QPushButton:checked {{ background: {MARCA_SUAVE}; border-color: {MARCA}; color: {MARCA_CLARA}; }}

    QPushButton#primario {{
        background: {MARCA};
        border: 1px solid {MARCA};
        color: #FFFFFF;
        font-weight: 600;
    }}
    QPushButton#primario:hover   {{ background: {MARCA_CLARA}; border-color: {MARCA_CLARA}; }}
    QPushButton#primario:pressed {{ background: {MARCA_PRESION}; border-color: {MARCA_PRESION}; }}
    QPushButton#primario:disabled{{ background: {BORDE_FUERTE}; border-color: {BORDE_FUERTE}; color: {TEXTO_TENUE}; }}

    QPushButton#peligro {{ color: {PELIGRO}; }}
    QPushButton#peligro:hover {{ border-color: {PELIGRO}; background: {PELIGRO_FONDO}; }}

    /* Botón "×" para quitar una fila (carrito de Vender). */
    QPushButton#quitarFila {{
        padding: 0px;
        border-radius: 6px;
        color: {TEXTO_SUAVE};
        font-size: 15pt;
        border: 1px solid {BORDE};
        background: {SUPERFICIE};
    }}
    QPushButton#quitarFila:hover {{ color: {PELIGRO}; border-color: {PELIGRO}; background: {PELIGRO_FONDO}; }}

    QPushButton#enlace {{
        background: transparent; border: none; color: {MARCA_CLARA};
        padding: 4px 6px; text-decoration: underline;
    }}
    QPushButton#enlace:hover {{ color: {MARCA_BRILLO}; background: transparent; }}

    /* ---- Campos ---- */
    QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit, QPlainTextEdit, QTextEdit {{
        background: {SUPERFICIE};
        border: 1px solid {BORDE_FUERTE};
        border-radius: 8px;
        padding: 7px 10px;
        selection-background-color: {MARCA};
        selection-color: #FFFFFF;
    }}
    QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus,
    QDateEdit:focus, QPlainTextEdit:focus, QTextEdit:focus {{
        border: 2px solid {MARCA};
        padding: 6px 9px;
    }}
    QLineEdit:disabled, QComboBox:disabled {{ background: {FONDO}; color: {TEXTO_TENUE}; }}
    QComboBox::drop-down {{ border: none; width: 22px; }}
    QComboBox QAbstractItemView {{
        background: {SUPERFICIE_2};
        border: 1px solid {BORDE_FUERTE};
        selection-background-color: {MARCA};
        selection-color: #FFFFFF;
        outline: none;
    }}

    /* ---- Tablas ---- */
    QTableView, QTreeView, QListView {{
        background: {SUPERFICIE};
        border: 1px solid {BORDE};
        border-radius: 10px;
        gridline-color: {BORDE};
        selection-background-color: {MARCA_SUAVE};
        selection-color: {TEXTO};
        alternate-background-color: {SUPERFICIE_2};
    }}
    QTableView::item, QTreeView::item, QListView::item {{ padding: 6px 8px; }}
    QHeaderView::section {{
        background: {SUPERFICIE_2};
        color: {TEXTO_SUAVE};
        border: none;
        border-bottom: 1px solid {BORDE};
        padding: 8px;
        font-weight: 600;
    }}
    QTableCornerButton::section {{ background: {SUPERFICIE_2}; border: none; }}

    /* ---- Tarjetas / paneles ---- */
    QFrame#tarjeta {{
        background: {SUPERFICIE};
        border: 1px solid {BORDE};
        border-radius: 12px;
    }}
    /* Tarjeta que además es un enlace (las cifras de Inicio). */
    QFrame#tarjetaLink {{
        background: {SUPERFICIE};
        border: 1px solid {BORDE};
        border-radius: 12px;
    }}
    QFrame#tarjetaLink:hover {{
        border-color: {MARCA};
        background: {SUPERFICIE_2};
    }}

    /* ---- Barra lateral ---- */
    #barraLateral {{ background: {LATERAL_FONDO}; }}
    QPushButton#navItem {{
        background: {LATERAL_FONDO};
        border-top: none;
        border-right: none;
        border-bottom: none;
        border-left: 3px solid {LATERAL_FONDO};
        border-radius: 0px;
        outline: none;
        color: {LATERAL_TEXTO};
        text-align: left;
        padding: 12px 18px 12px 15px;
        font-size: {TAMANO_BASE + 1}pt;
    }}
    QPushButton#navItem:hover {{
        background: {LATERAL_ACTIVO_FONDO};
        color: {LATERAL_TEXTO_ACTIVO};
    }}
    QPushButton#navItem:checked {{
        background: {LATERAL_ACTIVO_FONDO};
        color: {LATERAL_TEXTO_ACTIVO};
        border-left: 3px solid {MARCA};
        font-weight: 600;
    }}
    QLabel#marca {{ color: #FFFFFF; font-size: {TAMANO_TITULO}pt; font-weight: 700; letter-spacing: 2px; }}

    /* ---- Chips de estado ---- */
    QLabel#chipExito      {{ background: {EXITO_FONDO};       color: {EXITO};       border-radius: 10px; padding: 3px 10px; }}
    QLabel#chipAdvertencia{{ background: {ADVERTENCIA_FONDO}; color: {ADVERTENCIA}; border-radius: 10px; padding: 3px 10px; }}
    QLabel#chipPeligro    {{ background: {PELIGRO_FONDO};     color: {PELIGRO};     border-radius: 10px; padding: 3px 10px; }}

    /* ---- Barras de desplazamiento discretas ---- */
    QScrollBar:vertical   {{ background: transparent; width: 12px; margin: 2px; }}
    QScrollBar::handle:vertical {{ background: {BORDE_FUERTE}; border-radius: 5px; min-height: 30px; }}
    QScrollBar::handle:vertical:hover {{ background: {TEXTO_TENUE}; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
    QScrollBar:horizontal {{ background: transparent; height: 12px; margin: 2px; }}
    QScrollBar::handle:horizontal {{ background: {BORDE_FUERTE}; border-radius: 5px; min-width: 30px; }}

    QToolTip {{
        background: {SUPERFICIE_2};
        color: {TEXTO};
        border: 1px solid {BORDE_FUERTE};
        padding: 6px 8px;
        border-radius: 6px;
    }}

    QCheckBox {{ spacing: 8px; }}
    QCheckBox::indicator {{
        width: 18px; height: 18px;
        border: 1px solid {BORDE_FUERTE};
        border-radius: 5px;
        background: {SUPERFICIE};
    }}
    QCheckBox::indicator:checked {{
        background: {MARCA};
        border-color: {MARCA};
        image: none;
    }}
    """


def aplicar(app: QApplication) -> None:
    """Deja la QApplication con la paleta, la fuente y la hoja de estilo."""
    app.setStyle("Fusion")  # base predecible en cualquier Windows, ignora el tema del SO
    app.setPalette(_palette())
    app.setFont(fuente())
    app.setStyleSheet(qss())


def color_barra_titulo_win32() -> int:
    """`MARCA_OSCURA` en el formato COLORREF (0x00BBGGRR) que pide
    `utils/tema_ventana.aplicar_barra_titulo_azul`."""
    c = QColor(MARCA_OSCURA)
    return (c.blue() << 16) | (c.green() << 8) | c.red()
