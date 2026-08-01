import sys
import ctypes

DWMWA_CAPTION_COLOR = 35
DWMWA_TEXT_COLOR = 36

# COLORREF es formato 0x00BBGGRR (no RGB)
AZUL_BARRA_TITULO = 0x008A3A1E  # #1e3a8a
BLANCO_TEXTO = 0x00FFFFFF


def aplicar_barra_titulo_azul(ventana):
    """Colorea la barra de titulo nativa de Windows con el azul de marca en vez del negro por defecto."""
    if sys.platform != "win32":
        return
    try:
        hwnd = int(ventana.winId())
        dwmapi = ctypes.windll.dwmapi
        color = ctypes.c_int(AZUL_BARRA_TITULO)
        dwmapi.DwmSetWindowAttribute(hwnd, DWMWA_CAPTION_COLOR, ctypes.byref(color), ctypes.sizeof(color))
        texto = ctypes.c_int(BLANCO_TEXTO)
        dwmapi.DwmSetWindowAttribute(hwnd, DWMWA_TEXT_COLOR, ctypes.byref(texto), ctypes.sizeof(texto))
    except OSError:
        pass  # Windows anteriores a la version que soporta DWMWA_CAPTION_COLOR (10 22H2+)


def forzar_repintado_webview(vista):
    """Corrige el bug de QWebEngineView en Windows donde la textura de GPU
    queda invalida al maximizar/restaurar la ventana (pantalla negra hasta
    minimizar y maximizar de nuevo). Un pequeno cambio de tamano fuerza a
    Chromium a reconstruir la superficie sin desactivar la aceleracion por
    GPU (eso ultimo afecta el rendimiento general de toda la interfaz)."""
    tam = vista.size()
    vista.resize(tam.width(), tam.height() - 1)
    vista.resize(tam)
