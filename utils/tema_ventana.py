import sys
import ctypes

DWMWA_TRANSITIONS_FORCEDISABLED = 3
DWMWA_USE_IMMERSIVE_DARK_MODE = 20
DWMWA_CAPTION_COLOR = 35
DWMWA_TEXT_COLOR = 36

# COLORREF es formato 0x00BBGGRR (no RGB)
MORADO_BARRA_TITULO = 0x00951D4C  # #4c1d95
BLANCO_TEXTO = 0x00FFFFFF


def aplicar_barra_titulo_azul(ventana, color_colorref: int | None = None,
                              texto_colorref: int | None = None, oscuro: bool = True) -> bool:
    """Colorea la barra de titulo nativa de Windows con el color de marca.

    `color_colorref` va en formato COLORREF (0x00BBGGRR); si es None se usa el
    de la app vieja. La interfaz nueva pasa `interfaz.tema.color_barra_titulo_win32()`.

    IMPORTANTE: hay que llamarla con la ventana ya visible, desde `showEvent`.
    Qt recrea la ventana nativa al mostrarla, asi que el HWND que existe en
    __init__ no es el mismo que el de la ventana que acaba viendose: pintar
    aquel deja el color en una ventana que ya se destruyo, y la de verdad se
    queda con la barra negra por defecto.

    Devuelve True si Windows acepto el color.
    """
    if sys.platform != "win32":
        return False
    try:
        hwnd = int(ventana.winId())
        dwmapi = ctypes.windll.dwmapi
        color = ctypes.c_int(MORADO_BARRA_TITULO if color_colorref is None else color_colorref)
        resultado = dwmapi.DwmSetWindowAttribute(
            hwnd, DWMWA_CAPTION_COLOR, ctypes.byref(color), ctypes.sizeof(color)
        )
        texto = ctypes.c_int(BLANCO_TEXTO if texto_colorref is None else texto_colorref)
        dwmapi.DwmSetWindowAttribute(
            hwnd, DWMWA_TEXT_COLOR, ctypes.byref(texto), ctypes.sizeof(texto)
        )
        modo_oscuro = ctypes.c_int(1 if oscuro else 0)       # botones de la barra (minimizar, cerrar) claros u oscuros
        dwmapi.DwmSetWindowAttribute(
            hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE, ctypes.byref(modo_oscuro), ctypes.sizeof(modo_oscuro)
        )
        return resultado == 0
    except (OSError, AttributeError):
        # Windows anteriores a los que soportan DWMWA_CAPTION_COLOR (11 22000+).
        return False


def animaciones_de_ventana(ventana, activas: bool) -> bool:
    """Enciende o apaga las animaciones de Windows de esta ventana (abrir, ocultar, cerrar).

    Al cambiar de apariencia se abre una ventana y se cierra otra: con la animación, la nueva crece
    desde pequeña y semitransparente y la vieja se encoge, y las dos se ven a la vez como ventanitas
    fantasma. Se apagan durante el cambio y se vuelven a encender. True si Windows aceptó el cambio.
    """
    if sys.platform != "win32":
        return False
    try:
        valor = ctypes.c_int(0 if activas else 1)          # el atributo es «desactivar»
        resultado = ctypes.windll.dwmapi.DwmSetWindowAttribute(
            int(ventana.winId()), DWMWA_TRANSITIONS_FORCEDISABLED, ctypes.byref(valor), ctypes.sizeof(valor))
        return resultado == 0
    except (OSError, AttributeError):
        return False


def forzar_repintado_webview(vista):
    """Corrige el bug de QWebEngineView en Windows donde la textura de GPU
    queda invalida al maximizar/restaurar la ventana (pantalla negra hasta
    minimizar y maximizar de nuevo). Un pequeno cambio de tamano fuerza a
    Chromium a reconstruir la superficie sin desactivar la aceleracion por
    GPU (eso ultimo afecta el rendimiento general de toda la interfaz)."""
    tam = vista.size()
    vista.resize(tam.width(), tam.height() - 1)
    vista.resize(tam)
