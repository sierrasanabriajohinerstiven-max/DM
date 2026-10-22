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

import os
import sys

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPainter, QPalette, QPen, QPolygonF
from PySide6.QtWidgets import QApplication, QProxyStyle, QStyle, QStyleFactory

import config

# ─────────────────────────────────────────────────────────────────────────────
# APARIENCIA  ·  claro (como Mac) u oscuro
# ─────────────────────────────────────────────────────────────────────────────
#
# El modo se lee UNA vez, al abrir DM (todas las pantallas arman sus colores con estas
# constantes): de la variable DM_APARIENCIA (pruebas) o del archivo `apariencia.txt` de la
# carpeta de datos, que escribe Configuración. Valores: «claro», «oscuro» (por defecto) o «auto» (el de Windows).

ARCHIVO_APARIENCIA = config.DATA_DIR / "apariencia.txt"
MODOS = ("claro", "oscuro", "auto")


def _windows_en_oscuro() -> bool:
    if sys.platform != "win32":
        return False
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            return winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 0
    except OSError:
        return False


def modo_guardado() -> str:
    """Lo que eligió la persona: «claro», «oscuro» o «auto» (por defecto, oscuro)."""
    elegido = os.environ.get("DM_APARIENCIA", "")
    if elegido not in MODOS:
        try:
            elegido = ARCHIVO_APARIENCIA.read_text(encoding="utf-8").strip()
        except OSError:
            elegido = ""
    return elegido if elegido in MODOS else "oscuro"


def guardar_modo(modo: str) -> None:
    if modo not in MODOS:
        raise ValueError(modo)
    ARCHIVO_APARIENCIA.write_text(modo, encoding="utf-8")


def _modo_efectivo(elegido: str | None = None) -> str:
    m = elegido if elegido in MODOS else modo_guardado()
    return ("oscuro" if _windows_en_oscuro() else "claro") if m == "auto" else m


MODO = _modo_efectivo()
OSCURO = MODO == "oscuro"

_PALETAS = {
    "oscuro": {
        # marca (del logo: azul eléctrico)
        "MARCA": "#2970EE", "MARCA_CLARA": "#4C93FF", "MARCA_PRESION": "#1F63E0", "MARCA_SUAVE": "#15294B",
        "MARCA_OSCURA": "#0A1020", "MARCA_BRILLO": "#37B6FF", "MARCA_HOVER_ARRIBA": "#6AA8FF",
        # base
        "FONDO": "#0F1522", "SUPERFICIE": "#18202F", "SUPERFICIE_2": "#1E2839",
        "BORDE": "#2A3446", "BORDE_FUERTE": "#3C4A63",
        "TEXTO": "#EAEEF6", "TEXTO_SUAVE": "#9BA6BC", "TEXTO_TENUE": "#697488",
        # estados
        "EXITO": "#3FD180", "ADVERTENCIA": "#F5B942", "PELIGRO": "#F26D6D", "PELIGRO_HOVER": "#E5555B", "PELIGRO_BOTON": "#D9363E",
        "EXITO_FONDO": "#12331F", "ADVERTENCIA_FONDO": "#392B12", "PELIGRO_FONDO": "#3A1A1A",
        # superficies con degradado
        "BOTON_ARRIBA": "#243049", "BOTON_ABAJO": "#18202F", "BOTON_HOVER_ARRIBA": "#2B3957",
        "TARJETA_ARRIBA": "#1C2535",
        # barra lateral
        "LATERAL_FONDO": "#0A1020", "LATERAL_TEXTO": "#AEBAD1", "LATERAL_TEXTO_ACTIVO": "#FFFFFF",
        "LATERAL_ACTIVO_FONDO": "#1B2A4A", "LATERAL_HOVER": "#121B30", "LATERAL_TEXTO_TENUE": "#5E6A82",
        "LATERAL_MARCA": "#FFFFFF",
        "SOMBRA": "#000000",
    },
    "claro": {
        "MARCA": "#0770F0", "MARCA_CLARA": "#3D93FF", "MARCA_PRESION": "#0062D6", "MARCA_SUAVE": "#E2EEFF",
        "MARCA_OSCURA": "#E9ECF3", "MARCA_BRILLO": "#0A7AFF", "MARCA_HOVER_ARRIBA": "#62A8FF",
        "FONDO": "#F2F3F7", "SUPERFICIE": "#FFFFFF", "SUPERFICIE_2": "#F3F4F8",
        "BORDE": "#E3E5EB", "BORDE_FUERTE": "#CBCFD9",
        "TEXTO": "#1B1D23", "TEXTO_SUAVE": "#5D6372", "TEXTO_TENUE": "#8A90A0",
        "EXITO": "#157A3A", "ADVERTENCIA": "#945600", "PELIGRO": "#BE2626", "PELIGRO_HOVER": "#D13A3A", "PELIGRO_BOTON": "#BE2626",
        "EXITO_FONDO": "#E3F5EA", "ADVERTENCIA_FONDO": "#FFF0D2", "PELIGRO_FONDO": "#FDE6E6",
        "BOTON_ARRIBA": "#FFFFFF", "BOTON_ABAJO": "#F4F5F9", "BOTON_HOVER_ARRIBA": "#F6F8FC",
        "TARJETA_ARRIBA": "#FFFFFF",
        "LATERAL_FONDO": "#E8EBF2", "LATERAL_TEXTO": "#3A3F4C", "LATERAL_TEXTO_ACTIVO": "#12151C",
        "LATERAL_ACTIVO_FONDO": "#FFFFFF", "LATERAL_HOVER": "#DCE0EA", "LATERAL_TEXTO_TENUE": "#8A90A0",
        "LATERAL_MARCA": "#0A7AFF",
        "SOMBRA": "#1B2438",
    },
}
_P = _PALETAS[MODO]

#: Azul de acción: botones principales y resaltado de lo activo.
MARCA = _P["MARCA"]
#: Un punto más brillante: hover (sobre oscuro, "encender" es aclarar).
MARCA_CLARA = _P["MARCA_CLARA"]
#: Un punto más apagado: "presionado".
MARCA_PRESION = _P["MARCA_PRESION"]
#: Tinte azul muy suave: fondo de una fila seleccionada, de un aviso suave.
MARCA_SUAVE = _P["MARCA_SUAVE"]
#: Color de la barra de título de Windows.
MARCA_OSCURA = _P["MARCA_OSCURA"]
#: Brillo del logo: solo detalles finos.
MARCA_BRILLO = _P["MARCA_BRILLO"]
MARCA_HOVER_ARRIBA = _P["MARCA_HOVER_ARRIBA"]
#: Azul para TEXTO y enlaces: más claro sobre oscuro, más profundo sobre claro (que se lea).
TEXTO_MARCA = MARCA_CLARA if OSCURO else MARCA_PRESION

PALETA_MARCA = (MARCA, MARCA_CLARA, MARCA_PRESION, MARCA_SUAVE, MARCA_OSCURA)

FONDO = _P["FONDO"]                  # el lienzo de la app
SUPERFICIE = _P["SUPERFICIE"]        # tarjetas, tablas, campos
SUPERFICIE_2 = _P["SUPERFICIE_2"]    # filas alternas, cabeceras de tabla, hover
BORDE = _P["BORDE"]                  # líneas divisorias
BORDE_FUERTE = _P["BORDE_FUERTE"]    # contorno de un campo, de un botón

TEXTO = _P["TEXTO"]                  # texto principal
TEXTO_SUAVE = _P["TEXTO_SUAVE"]      # etiquetas, ayudas, datos secundarios
TEXTO_TENUE = _P["TEXTO_TENUE"]      # placeholders, marcas de agua

# Estados. Se usan en cifras, chips y mensajes; nunca como color de adorno.
EXITO = _P["EXITO"]
ADVERTENCIA = _P["ADVERTENCIA"]
PELIGRO = _P["PELIGRO"]
PELIGRO_HOVER = _P["PELIGRO_HOVER"]
#: Rojo de los botones rellenos (texto blanco encima): más oscuro que el rojo de los textos.
PELIGRO_BOTON = _P["PELIGRO_BOTON"]

# Fondo tenue para los chips (el color va como texto encima).
EXITO_FONDO = _P["EXITO_FONDO"]
ADVERTENCIA_FONDO = _P["ADVERTENCIA_FONDO"]
PELIGRO_FONDO = _P["PELIGRO_FONDO"]

BOTON_ARRIBA = _P["BOTON_ARRIBA"]
BOTON_ABAJO = _P["BOTON_ABAJO"]
BOTON_HOVER_ARRIBA = _P["BOTON_HOVER_ARRIBA"]
TARJETA_ARRIBA = _P["TARJETA_ARRIBA"]
SOMBRA = _P["SOMBRA"]

# Semáforo de la cartera (mismos cortes que `deuda_controller._estado_plazo`).
SEMAFORO = {
    "vencida": PELIGRO,
    "rojo": "#F87171" if OSCURO else "#E5484D",
    "naranja": "#F5A742" if OSCURO else "#D97A06",
    "verde": EXITO,
}

# Barra lateral.
LATERAL_FONDO = _P["LATERAL_FONDO"]
LATERAL_TEXTO = _P["LATERAL_TEXTO"]
LATERAL_TEXTO_ACTIVO = _P["LATERAL_TEXTO_ACTIVO"]
LATERAL_ACTIVO_FONDO = _P["LATERAL_ACTIVO_FONDO"]
LATERAL_HOVER = _P["LATERAL_HOVER"]
LATERAL_TEXTO_TENUE = _P["LATERAL_TEXTO_TENUE"]
LATERAL_MARCA = _P["LATERAL_MARCA"]


# ─────────────────────────────────────────────────────────────────────────────
# Tipografía
# ─────────────────────────────────────────────────────────────────────────────

# «Segoe UI Variable» es la fuente de Windows 11, la más parecida a la de Mac; si no está, la de siempre.
FUENTES = ["Segoe UI Variable Text", "Segoe UI", "Inter", "Roboto", "Arial", "sans-serif"]

TAMANO_BASE = 11        # pt
TAMANO_TITULO = 26      # pt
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
    p.setColor(QPalette.ColorRole.Link, _qcolor(TEXTO_MARCA))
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
    QLabel#titulo    {{ font-size: {TAMANO_TITULO}pt; font-weight: 700; }}
    QLabel#subtitulo {{ color: {TEXTO_SUAVE}; }}
    QLabel#ayuda     {{ color: {TEXTO_SUAVE}; font-size: {TAMANO_AYUDA}pt; }}
    QLabel#cifra     {{ font-size: {TAMANO_CIFRA}pt; font-weight: 700; }}
    QLabel#seccionTitulo {{ font-size: {b + 1}pt; font-weight: 600; }}

    /* ---- Botones ---- */
    QPushButton {{
        background: {_degradado(BOTON_ARRIBA, BOTON_ABAJO)};
        border: 1px solid {BORDE_FUERTE};
        border-radius: 10px;
        padding: 9px 18px;
        min-height: 18px;
    }}
    QPushButton:hover   {{ border-color: {TEXTO_TENUE}; background: {_degradado(BOTON_HOVER_ARRIBA, BOTON_ABAJO)}; }}
    QPushButton:pressed {{ background: {FONDO}; }}
    QPushButton:disabled{{ color: {TEXTO_TENUE}; border-color: {BORDE}; background: {FONDO}; }}
    QPushButton:checked {{ background: {MARCA_SUAVE}; border-color: {MARCA}; color: {TEXTO_MARCA}; }}

    QPushButton#primario {{
        background: {_degradado(MARCA_CLARA, MARCA)}; border: 1px solid {MARCA}; color: #FFFFFF; font-weight: 600;
    }}
    QPushButton#primario:hover   {{ background: {_degradado(MARCA_HOVER_ARRIBA, MARCA_CLARA)}; border-color: {MARCA_CLARA}; }}
    QPushButton#primario:pressed {{ background: {MARCA_PRESION}; border-color: {MARCA_PRESION}; }}
    QPushButton#primario:disabled{{ background: {BORDE_FUERTE}; border-color: {BORDE_FUERTE}; color: {TEXTO_TENUE}; }}

    QPushButton#botonGrande {{
        background: {_degradado(MARCA_CLARA, MARCA)}; border: 1px solid {MARCA}; color: #FFFFFF;
        font-size: {b + 5}pt; font-weight: 700; letter-spacing: 3px; border-radius: 16px;
    }}
    QPushButton#botonGrande:hover   {{ background: {_degradado(MARCA_HOVER_ARRIBA, MARCA_CLARA)}; border-color: {MARCA_CLARA}; }}
    QPushButton#botonGrande:pressed {{ background: {MARCA_PRESION}; }}

    QPushButton#botonVender {{
        background: {_degradado("#35C75C", "#1F9E44")}; border: 1px solid #1F9E44; color: #FFFFFF;
        font-size: {b + 5}pt; font-weight: 700; letter-spacing: 3px; border-radius: 16px;
    }}
    QPushButton#botonVender:hover   {{ background: {_degradado("#4BD672", "#27AD4F")}; border-color: #27AD4F; }}
    QPushButton#botonVender:pressed {{ background: #1A8A3B; }}

    QPushButton#peligro {{ color: {PELIGRO}; }}
    QPushButton#peligro:hover {{ border-color: {PELIGRO}; background: {PELIGRO_FONDO}; }}

    QPushButton#quitarFila {{
        padding: 0px; border-radius: 6px; color: {TEXTO_SUAVE}; font-size: 15pt;
        border: 1px solid {BORDE}; background: {SUPERFICIE};
    }}
    QPushButton#quitarFila:hover {{ color: {PELIGRO}; border-color: {PELIGRO}; background: {PELIGRO_FONDO}; }}

    QPushButton#enlace {{
        background: transparent; border: none; color: {TEXTO_MARCA};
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
    QCalendarWidget QToolButton:hover {{ background: {MARCA_SUAVE}; color: {TEXTO_MARCA}; }}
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
        background: {_degradado(TARJETA_ARRIBA, SUPERFICIE)};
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
        border: 1px solid transparent;
        border-radius: 12px;
        outline: none;
        color: {LATERAL_TEXTO};
        text-align: left;
        padding: 8px 12px;
        margin: 1px 12px;
        font-size: {b + 1}pt;
    }}
    QPushButton#navItem:hover {{ background: {LATERAL_HOVER}; color: {LATERAL_TEXTO_ACTIVO}; }}
    QPushButton#navItem:checked {{
        background: {LATERAL_ACTIVO_FONDO};
        border: 1px solid {BORDE};
        color: {LATERAL_TEXTO_ACTIVO};
        font-weight: 700;
    }}
    QLabel#marca {{
        color: {LATERAL_MARCA}; font-size: {TAMANO_TITULO + 4}pt; font-weight: 800; letter-spacing: 4px;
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
    if not isinstance(app.style(), _EstiloFlechas):
        app.setStyle(_EstiloFlechas(QStyleFactory.create("Fusion")))
    app.setPalette(_palette())
    app.setFont(fuente())
    app.setStyleSheet(qss())


def color_barra_titulo_win32() -> int:
    """`MARCA_OSCURA` en el formato COLORREF (0x00BBGGRR) que pide
    `utils/tema_ventana.aplicar_barra_titulo_azul`."""
    c = QColor(MARCA_OSCURA)
    return (c.blue() << 16) | (c.green() << 8) | c.red()


def color_texto_barra_titulo_win32() -> int:
    """El texto de la barra de título: blanco sobre oscuro, casi negro sobre claro (COLORREF)."""
    c = QColor(TEXTO if not OSCURO else "#FFFFFF")
    return (c.blue() << 16) | (c.green() << 8) | c.red()


def recargar(elegido: str | None = None) -> None:
    """Vuelve a calcular todos los colores con la apariencia elegida, sin reiniciar DM.

    Después hay que llamar a `aplicar(app)` y volver a armar las pantallas (cada una arma sus
    colores al crearse), que es lo que hace `VentanaPrincipal.aplicar_apariencia`.
    """
    global MODO, OSCURO, _P, PALETA_MARCA, SEMAFORO
    MODO = _modo_efectivo(elegido)
    OSCURO = MODO == "oscuro"
    _P = _PALETAS[MODO]
    g = globals()
    for nombre in _PALETAS["oscuro"]:
        g[nombre] = _P[nombre]
    g["TEXTO_MARCA"] = _P["MARCA_CLARA"] if OSCURO else _P["MARCA_PRESION"]
    PALETA_MARCA = (_P["MARCA"], _P["MARCA_CLARA"], _P["MARCA_PRESION"], _P["MARCA_SUAVE"], _P["MARCA_OSCURA"])
    SEMAFORO = {
        "vencida": _P["PELIGRO"],
        "rojo": "#F87171" if OSCURO else "#E5484D",
        "naranja": "#F5A742" if OSCURO else "#D97A06",
        "verde": _P["EXITO"],
    }
