"""Interfaz nativa de Stith (PySide6 / QWidget).

Reemplaza a `assets/web/` y a `views/` (la vieja pantalla web dentro de
Chromium). La lógica de negocio no cambia: cada pantalla llama a los mismos
`controllers/` de siempre, pero a través de `interfaz.servicio_datos` para no
congelar la ventana.
"""
