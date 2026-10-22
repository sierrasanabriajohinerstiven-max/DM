"""Configuración — las copias de seguridad de tus datos y la vista previa de las impresiones.

Cada día, al abrir, DM guarda una copia sola. Aquí puedes hacer una copia a
mano, restaurar una anterior, o llevarte una copia a otro computador (USB, nube).
Todo vive en tu carpeta de Documentos para que la encuentres fácil.
"""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout)

import config
from controllers.backup_controller import BackupController
from interfaz import muestras_impresion, tema
from interfaz.dialogos.base import confirmar_escribiendo
from interfaz.paginas.base import PaginaBase
from interfaz.widgets.barra_acciones import BarraAcciones
from interfaz.widgets.tabla import Columna, TablaLista
from interfaz.dialogos.mensaje import Mensaje

ETIQUETA_TIPO = {"auto": "Automática", "manual": "Manual",
                 "importada": "Importada", "previa": "Previa a restaurar"}


class PaginaConfiguracion(PaginaBase):
    titulo = "Configuración"
    proposito = ("Las copias de seguridad de tus datos. Cada día se guarda una "
                 "sola; aquí puedes hacer más, restaurar una, o llevarte una a otro lado.")
    refresca_siempre = True

    def __init__(self, servicio):
        super().__init__(servicio)
        self._bc = BackupController()

        self._info = QLabel("")
        self._info.setObjectName("ayuda")
        self._info.setWordWrap(True)
        self.contenido.addWidget(self._info)

        barra = QHBoxLayout()
        b_crear = QPushButton("Crear una copia ahora")
        b_crear.setObjectName("primario")
        b_crear.clicked.connect(self._crear)
        b_abrir = QPushButton("Abrir la carpeta de copias")
        b_abrir.clicked.connect(lambda: self._bc.abrir_carpeta())
        b_traer = QPushButton("Traer una copia de otro computador…")
        b_traer.clicked.connect(self._importar)
        barra.addWidget(b_crear)
        barra.addWidget(b_abrir)
        barra.addWidget(b_traer)
        barra.addStretch(1)
        self.contenido.addLayout(barra)

        self.tabla = TablaLista(
            [
                Columna("Fecha", "fecha", estirar=True),
                Columna("Tipo", "tipo_etiqueta", ancho=170),
                Columna("Tamaño", "tamano_kb", ancho=110,
                        formato=lambda v: f"{v:g} KB", alinear_derecha=True),
            ],
            placeholder="Busca una copia por fecha…",
            buscar_en=("nombre", "fecha"),
            vacio="Todavía no hay copias de seguridad.",
            id_tabla="copias",
        )
        acciones = [
            ("Restaurar esta copia", self._restaurar),
            ("Guardarla en otro lugar (USB, nube)", self._exportar),
            ("Borrar esta copia", self._eliminar),
        ]
        self.tabla.con_acciones(acciones)
        self.tabla.seleccion.connect(lambda f: self._barra.mostrar_para(f))
        self.agregar(self.tabla, estirar=1)

        self._barra = BarraAcciones(
            acciones, etiqueta=lambda f: f"Copia del {f['fecha']}  ({f['tipo_etiqueta']})")
        self.contenido.addWidget(self._barra)

        # ---- apariencia: claro, oscuro o el de Windows ----
        apariencia = QFrame()
        apariencia.setObjectName("tarjeta")
        al = QVBoxLayout(apariencia)
        al.setContentsMargins(16, 14, 16, 14)
        titulo_a = QLabel("Apariencia")
        titulo_a.setStyleSheet("font-weight: 700;")
        al.addWidget(titulo_a)
        ayuda_a = QLabel("Cómo se ve DM. El cambio se nota al cerrar y volver a abrir el programa.")
        ayuda_a.setObjectName("ayuda")
        ayuda_a.setWordWrap(True)
        al.addWidget(ayuda_a)
        fila_a = QHBoxLayout()
        self._botones_apariencia = {}
        grupo_a = QButtonGroup(self)
        for clave, texto in (("claro", "Claro"), ("oscuro", "Oscuro"), ("auto", "Como Windows")):
            b = QPushButton(texto)
            b.setCheckable(True)
            b.setChecked(clave == tema.modo_guardado())
            b.clicked.connect(lambda _=False, k=clave: self._elegir_apariencia(k))
            grupo_a.addButton(b)
            self._botones_apariencia[clave] = b
            fila_a.addWidget(b)
        fila_a.addStretch(1)
        al.addLayout(fila_a)
        self.contenido.addWidget(apariencia)

        # ---- vista previa de las impresiones (con datos de ejemplo) ----
        muestras = QFrame()
        muestras.setObjectName("tarjeta")
        ml = QVBoxLayout(muestras)
        ml.setContentsMargins(16, 14, 16, 14)
        titulo_m = QLabel("Ver cómo salen las impresiones")
        titulo_m.setStyleSheet("font-weight: 700;")
        ml.addWidget(titulo_m)
        ayuda_m = QLabel("Muestra cada documento con datos de ejemplo, aunque todavía no tengas ventas, "
                         "clientes ni pedidos. No se guarda nada ni se gasta un número de factura.")
        ayuda_m.setObjectName("ayuda")
        ayuda_m.setWordWrap(True)
        ml.addWidget(ayuda_m)
        fila_m = QHBoxLayout()
        self._botones_muestra = {}
        for clave, texto, ayuda in muestras_impresion.DOCUMENTOS:
            b = QPushButton(texto)
            b.setToolTip(ayuda)
            b.clicked.connect(lambda _=False, k=clave: self._ver_muestra(k))
            self._botones_muestra[clave] = b
            fila_m.addWidget(b)
        fila_m.addStretch(1)
        ml.addLayout(fila_m)
        self.contenido.addWidget(muestras)

        # ---- zona peligrosa ----
        peligro = QFrame()
        peligro.setObjectName("zonaPeligro")
        pl = QVBoxLayout(peligro)
        pl.setContentsMargins(16, 14, 16, 14)
        t = QLabel("Zona peligrosa · Empezar de cero")
        t.setStyleSheet(f"font-weight: 700; color: {tema.PELIGRO};")
        pl.addWidget(t)
        aviso = QLabel("Borra todos los productos, clientes, ventas y fiados. Antes "
                       "te obliga a guardar una copia. No se puede deshacer.")
        aviso.setObjectName("ayuda")
        aviso.setWordWrap(True)
        pl.addWidget(aviso)

        fila_botones = QHBoxLayout()
        b_limpiar = QPushButton("Limpiar datos de prueba (mantener productos)…")
        b_limpiar.setObjectName("peligro")
        b_limpiar.clicked.connect(self._limpiar_manteniendo_productos)
        fila_botones.addWidget(b_limpiar)
        b_borrar = QPushButton("Borrar todos los datos…")
        b_borrar.setObjectName("peligro")
        b_borrar.clicked.connect(self._borrar_todo)
        fila_botones.addWidget(b_borrar)
        fila_botones.addStretch(1)
        pl.addLayout(fila_botones)
        self.contenido.addWidget(peligro)

        version = QLabel(f"DM versión {config.VERSION}")
        version.setObjectName("ayuda")
        version.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.contenido.addWidget(version)

    # ------------------------------------------------------------------ muestras

    def _elegir_apariencia(self, modo: str) -> None:
        try:
            tema.guardar_modo(modo)
        except OSError as e:
            Mensaje.warning(self, "Apariencia", f"No se pudo guardar la elección: {e}")
            return
        self.window().avisar("Listo. Cierra y vuelve a abrir DM para ver la nueva apariencia.", "info")

    def _asegurar_motor(self):
        if getattr(self, "_motor", None) is None:
            from facturas.impresora import MotorFacturas
            self._motor = MotorFacturas(self)
        return self._motor

    def _ver_muestra(self, clave: str) -> None:
        muestras_impresion.mostrar(clave, self, self._asegurar_motor)

    # ------------------------------------------------------------------ datos

    def refrescar(self) -> None:
        self.servicio.ejecutar(
            self._bc.resumen,
            al_terminar=self._datos,
            al_fallar=lambda m: Mensaje.warning(self, "Copias", m),
        )

    def _datos(self, r: dict) -> None:
        ultima = r["ultima"] or "todavía ninguna"
        self._info.setText(
            f"Última copia: {ultima}. Se guarda una automática cada día al abrir.\n"
            f"Carpeta: {r['carpeta']}")
        self.tabla.cargar(r["copias"])

    # ------------------------------------------------------------------ acciones

    def _crear(self) -> None:
        self.servicio.ejecutar(
            self._bc.crear, "manual",
            al_terminar=lambda res: (
                (self.window().avisar("Copia de seguridad creada."), self.refrescar())
                if res.get("ok") else
                Mensaje.warning(self, "Copia", res.get("error", "No se pudo."))),
        )

    def _importar(self) -> None:
        ruta, _ = QFileDialog.getOpenFileName(
            self, "Elige la copia (.db)", "", "Base de datos (*.db)")
        if not ruta:
            return
        self.servicio.ejecutar(
            self._bc.importar, ruta,
            al_terminar=lambda res: self._tras(res, "Copia traída. Ya aparece en la lista.",
                                              recargar=True),
        )

    def _restaurar(self, fila: dict | None) -> None:
        if not fila:
            return
        if not confirmar_escribiendo(
            self, "Restaurar copia",
            f"Vas a reemplazar TODOS los datos de ahora por los de la copia del "
            f"<b>{fila['fecha']}</b>. Se guarda una copia de lo de ahora por si "
            "acaso, y después tendrás que cerrar y volver a abrir DM.",
            "RESTAURAR",
        ):
            return
        self.servicio.ejecutar(
            self._bc.restaurar, fila["nombre"],
            al_terminar=lambda res: (
                Mensaje.information(
                    self, "Restaurado",
                    "Listo. Cierra DM y vuelve a abrirlo para ver los datos restaurados.")
                if res.get("ok") else
                Mensaje.warning(self, "Restaurar", res.get("error", "No se pudo."))),
        )

    def _exportar(self, fila: dict | None) -> None:
        if not fila:
            return
        ruta, _ = QFileDialog.getSaveFileName(
            self, "Guardar la copia en…", fila["nombre"], "Base de datos (*.db)")
        if not ruta:
            return
        self.servicio.ejecutar(
            self._bc.exportar, fila["nombre"], ruta,
            al_terminar=lambda res: self._tras(res, f"Copia guardada en:\n{ruta}"),
        )

    def _eliminar(self, fila: dict | None) -> None:
        if not fila:
            return
        if fila["tipo"] == "previa":
            Mensaje.information(self, "Copia", "Las copias 'previas a restaurar' se "
                                    "conservan a propósito, por si hizo falta volver atrás.")
        if Mensaje.question(
            self, "Borrar copia",
            f"¿Borrar la copia del {fila['fecha']}? No se puede deshacer.",
        ) != Mensaje.StandardButton.Yes:
            return
        self.servicio.ejecutar(
            self._bc.eliminar, fila["nombre"],
            al_terminar=lambda res: self._tras(res, "Copia borrada.", recargar=True),
        )

    def _limpiar_manteniendo_productos(self) -> None:
        if not confirmar_escribiendo(
            self, "Limpiar datos de prueba",
            "Borra clientes, ventas, fiados, recibos, caja, pedidos e historial. "
            "<b>Los productos (con su stock, categorías y presentaciones) se "
            "quedan tal cual están.</b> Primero te pedirá dónde guardar una copia "
            "de todo (obligatorio): si no la guardas, no se borra nada.",
            "LIMPIAR",
        ):
            return
        sugerido = f"dm_antes_de_limpiar_{datetime.now():%Y-%m-%d_%H%M%S}.db"
        ruta, _ = QFileDialog.getSaveFileName(
            self, "Guarda la copia obligatoria antes de limpiar", sugerido,
            "Base de datos (*.db)")
        if not ruta:
            Mensaje.information(self, "Cancelado", "No se borró nada.")
            return
        self.servicio.ejecutar(
            self._bc.limpiar_manteniendo_productos, ruta,
            al_terminar=lambda res: (
                Mensaje.information(
                    self, "Listo",
                    "Se limpiaron los datos de prueba. Los productos se conservaron. "
                    "Cierra DM y vuelve a abrirlo.")
                if res.get("ok") else
                Mensaje.warning(self, "No se borró", res.get("error", "Falló."))),
        )

    def _borrar_todo(self) -> None:
        if not confirmar_escribiendo(
            self, "Borrar todos los datos",
            "Esto deja DM como recién instalado: <b>sin productos, sin clientes, "
            "sin ventas ni fiados</b>. Primero te pedirá dónde guardar una copia "
            "de todo (obligatorio): si no la guardas, no se borra nada.",
            "BORRAR TODO",
        ):
            return
        sugerido = f"dm_antes_de_borrar_{datetime.now():%Y-%m-%d_%H%M%S}.db"
        ruta, _ = QFileDialog.getSaveFileName(
            self, "Guarda la copia obligatoria antes de borrar", sugerido,
            "Base de datos (*.db)")
        if not ruta:
            Mensaje.information(self, "Cancelado", "No se borró nada.")
            return
        self.servicio.ejecutar(
            self._bc.borrar_todo, ruta,
            al_terminar=lambda res: (
                Mensaje.information(
                    self, "Listo",
                    "Se borró todo. Cierra DM y vuelve a abrirlo.")
                if res.get("ok") else
                Mensaje.warning(self, "No se borró", res.get("error", "Falló."))),
        )

    def _tras(self, res: dict, mensaje_ok: str, *, recargar: bool = False) -> None:
        if res.get("ok"):
            Mensaje.information(self, "Listo", mensaje_ok)
            if recargar:
                self.refrescar()
        else:
            Mensaje.warning(self, "No se pudo", res.get("error", "Falló la operación."))
