"""Los cuadros de mensaje de DM: una hoja redondeada con ícono, título, texto y botones grandes.

Reemplaza al cuadro gris de Windows (`QMessageBox`) con la misma forma de uso:

    Mensaje.information(self, "Título", "Texto")
    Mensaje.warning(self, "No se pudo guardar", "Revisa el nombre.")
    if Mensaje.question(self, "Borrar cliente", "¿Borrar a «Ana»?") == Mensaje.StandardButton.Yes: ...

y una forma nueva para varias salidas, que devuelve el texto del botón elegido:

    eleccion = Mensaje.opciones(self, "Venta N.º 0007", "Venta registrada.", "¿Necesitas la factura?",
                                [("No, gracias", "normal"), ("Ver la factura", "principal")])
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from interfaz import tema

# tipo -> (símbolo, color del símbolo, fondo del círculo)
_ICONOS = {
    "info": ("i", tema.TEXTO_MARCA, tema.MARCA_SUAVE),
    "aviso": ("!", tema.ADVERTENCIA, tema.ADVERTENCIA_FONDO),
    "error": ("×", tema.PELIGRO, tema.PELIGRO_FONDO),
    "pregunta": ("?", tema.TEXTO_MARCA, tema.MARCA_SUAVE),
    "ok": ("✓", tema.EXITO, tema.EXITO_FONDO),
}

# Lo que se borra o se pierde: el botón de confirmar va en rojo y Enter elige la salida segura.
_DESTRUCTIVAS = {
    "Borrar": ("Borrar", "Cancelar"),
    "Cancelar venta": ("Vaciar el carrito", "Seguir vendiendo"),
}

ANCHO_TEXTO = 340


class Mensaje(QDialog):
    StandardButton = QMessageBox.StandardButton        # el mismo enum que ya usa el resto del código

    def __init__(self, parent: QWidget | None, tipo: str, titulo: str, texto: str = "", detalle: str = "",
                 botones: list[tuple[str, str]] | None = None, seguro: int | None = None):
        """`botones`: [(texto, rol)] con rol «principal», «normal» o «peligro». `seguro` es el índice del
        botón que Esc y Enter eligen (por defecto, el principal o el último)."""
        super().__init__(parent)
        self.setWindowTitle(titulo)
        self.setModal(True)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.eleccion: str | None = None

        botones = botones or [("Aceptar", "principal")]
        fuera = QVBoxLayout(self)
        fuera.setContentsMargins(30, 24, 30, 36)               # aire para que quepa la sombra

        hoja = QFrame()
        hoja.setObjectName("hojaMensaje")
        sombra = QGraphicsDropShadowEffect(hoja)
        sombra.setBlurRadius(46)
        sombra.setOffset(0, 14)
        sombra.setColor(QColor(0, 0, 0, 170))
        hoja.setGraphicsEffect(sombra)
        fuera.addWidget(hoja)

        lay = QVBoxLayout(hoja)
        lay.setContentsMargins(30, 28, 30, 22)
        lay.setSpacing(10)
        lay.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        simbolo, color, fondo = _ICONOS.get(tipo, _ICONOS["info"])
        circulo = QLabel(simbolo)
        circulo.setObjectName("iconoMensaje")
        circulo.setFixedSize(58, 58)
        circulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        circulo.setStyleSheet(
            f"background: {fondo}; color: {color}; border: 2px solid {color}; border-radius: 29px;"
            "font-size: 24pt; font-weight: 700;")
        lay.addWidget(circulo, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addSpacing(6)

        for contenido, nombre in ((titulo, "tituloMensaje"), (texto, "textoMensaje"), (detalle, "detalleMensaje")):
            if not contenido:
                continue
            e = QLabel(contenido)
            e.setObjectName(nombre)
            e.setWordWrap(True)
            e.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
            e.setFixedWidth(ANCHO_TEXTO)
            lay.addWidget(e, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addSpacing(14)

        fila = QHBoxLayout()
        fila.setSpacing(10)
        if seguro is None:
            seguro = next((i for i, (_, rol) in enumerate(botones) if rol == "principal"), len(botones) - 1)
        self._seguro = seguro
        for i, (nombre_boton, rol) in enumerate(botones):
            b = QPushButton(nombre_boton)
            b.setObjectName({"principal": "primario", "peligro": "peligroLleno"}.get(rol, "mensajeNormal"))
            b.setMinimumHeight(40)
            b.setMinimumWidth(max(110, b.fontMetrics().boundingRect(nombre_boton).width() + 64))   # que el texto quepa
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setAutoDefault(False)
            b.setDefault(i == seguro)
            b.clicked.connect(lambda _=False, n=nombre_boton: self._elegir(n))
            fila.addWidget(b, 1)
            if i == seguro:
                b.setFocus()
        lay.addLayout(fila)
        self._botones = botones
        self.setMinimumWidth(ANCHO_TEXTO + 60 + 60)

    def _elegir(self, nombre: str) -> None:
        self.eleccion = nombre
        self.accept()

    def reject(self) -> None:                      # Esc o cerrar: la salida segura
        self.eleccion = self._botones[self._seguro][0]
        super().reject()

    def showEvent(self, evento) -> None:           # noqa: N802
        super().showEvent(evento)
        base = self.parentWidget().window() if self.parentWidget() else None
        if base is not None:
            c = base.geometry().center()
            self.move(c.x() - self.width() // 2, c.y() - self.height() // 2)

    # ------------------------------------------------------------------ uso corto

    @staticmethod
    def _mostrar(parent, tipo, titulo, texto, detalle="", botones=None, seguro=None) -> str:
        d = Mensaje(parent, tipo, titulo, texto, detalle, botones, seguro)
        d.exec()
        return d.eleccion or ""

    @staticmethod
    def information(parent, titulo: str, texto: str = "", *_a, **_k):
        Mensaje._mostrar(parent, "info", titulo, texto)
        return Mensaje.StandardButton.Ok

    @staticmethod
    def warning(parent, titulo: str, texto: str = "", *_a, **_k):
        Mensaje._mostrar(parent, "aviso", titulo, texto)
        return Mensaje.StandardButton.Ok

    @staticmethod
    def critical(parent, titulo: str, texto: str = "", *_a, **_k):
        Mensaje._mostrar(parent, "error", titulo, texto)
        return Mensaje.StandardButton.Ok

    @staticmethod
    def question(parent, titulo: str, texto: str = "", *_a, **_k):
        """Sí / No. Si lo que se pregunta borra algo, el botón de confirmar va en rojo y Enter cancela."""
        for inicio, (si, no) in _DESTRUCTIVAS.items():
            if titulo.startswith(inicio):
                eleccion = Mensaje._mostrar(parent, "aviso", titulo, texto, "",
                                            [(no, "normal"), (si, "peligro")], seguro=0)
                return Mensaje.StandardButton.Yes if eleccion == si else Mensaje.StandardButton.No
        eleccion = Mensaje._mostrar(parent, "pregunta", titulo, texto, "",
                                    [("No", "normal"), ("Sí", "principal")])
        return Mensaje.StandardButton.Yes if eleccion == "Sí" else Mensaje.StandardButton.No

    @staticmethod
    def opciones(parent, titulo: str, texto: str, detalle: str, botones: list[tuple[str, str]],
                 tipo: str = "ok") -> str:
        """Varias salidas. Devuelve el texto del botón elegido (Esc elige la última «normal»)."""
        seguro = next((i for i, (_, rol) in enumerate(botones) if rol == "normal"), None)
        return Mensaje._mostrar(parent, tipo, titulo, texto, detalle, botones, seguro)


def estilos() -> str:
    """Las reglas del cuadro, para sumarlas a la hoja de estilo de la aplicación."""
    return f"""
    QFrame#hojaMensaje {{
        background: {tema.SUPERFICIE}; border: 1px solid {tema.BORDE_FUERTE}; border-radius: 20px;
    }}
    QLabel#tituloMensaje {{ font-size: 15pt; font-weight: 700; color: {tema.TEXTO}; }}
    QLabel#textoMensaje  {{ font-size: 11pt; color: {tema.TEXTO_SUAVE}; }}
    QLabel#detalleMensaje {{ font-size: 11pt; font-weight: 600; color: {tema.TEXTO}; }}
    QPushButton#mensajeNormal {{
        background: {tema.SUPERFICIE_2}; border: 1px solid {tema.BORDE_FUERTE}; border-radius: 11px;
        font-weight: 600;
    }}
    QPushButton#mensajeNormal:hover {{ background: {tema.BORDE}; }}
    QPushButton#peligroLleno {{
        background: {tema.PELIGRO_BOTON}; border: 1px solid {tema.PELIGRO_BOTON}; border-radius: 11px;
        color: #FFFFFF; font-weight: 700;
    }}
    QPushButton#peligroLleno:hover {{ background: {tema.PELIGRO_HOVER}; border-color: {tema.PELIGRO_HOVER}; }}
    """
