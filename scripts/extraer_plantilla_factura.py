"""Saca la plantilla de la factura de la interfaz vieja y la deja como un
paquete suelto en `assets/factura/`.

POR QUÉ
-------
El HTML/CSS de la factura de venta y del recibo de abono está muy afinado
(medidas en cm para hoja carta, encogido del texto largo midiéndolo con canvas,
paginación a partir de 24 ítems). Reescribirlo desde cero para la interfaz
nueva sería arriesgado y el resultado tiene que salir idéntico en papel. En vez
de eso, la interfaz nueva lo IMPRIME con un QWebEngineView oculto que carga este
mismo HTML/CSS/JS. (Plan §6, opción 6.a.)

Este script copia los trozos correctos de `assets/web/dashboard.css` y
`dashboard.js` a `assets/factura/`. Se vuelve a correr si esos archivos
cambian. No se ejecuta en el arranque de la app.

    python scripts\\extraer_plantilla_factura.py
"""

from __future__ import annotations

import shutil
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
WEB = RAIZ / "assets" / "web"
DESTINO = RAIZ / "assets" / "factura"

# Rangos (1-indexados, inclusivos) medidos sobre los archivos de la v1.0.3.
# Si dashboard.* cambia mucho, revisar estos números.
CSS_VARS = (25, 30)          # el bloque :root con --azul-oscuro / --azul-medio / --azul-claro
CSS_FACTURA = (4183, 4786)   # desde el comentario "Factura de venta" hasta ".factura-legal div"
JS_FACTURA = (2104, 2489)    # helpers + hojaFactura + hojaAbono (sin la parte que toca el DOM del dashboard)

# La factura hereda los nombres "--azul-*" del diseño viejo, pero los valores
# eran morados. Con el renombre a DM se pasan al azul de la marca (tonos
# pensados para papel blanco: --azul-oscuro es texto y filetes; --azul-medio se
# usa de fondo con letra blanca encima).
COLORES_FACTURA = {
    "--azul-oscuro": "#1F4E9C",
    "--azul-medio": "#2E7DFF",
    "--azul-claro": "#4C93FF",
    "--verde": "#1E9E5A",
}


def _lineas(archivo: Path, desde: int, hasta: int) -> str:
    todas = archivo.read_text(encoding="utf-8").splitlines()
    return "\n".join(todas[desde - 1:hasta])


def _verificar(texto: str, *debe_contener: str) -> None:
    faltan = [m for m in debe_contener if m not in texto]
    if faltan:
        raise SystemExit(
            f"El trozo extraído no contiene {faltan!r}. "
            "dashboard.css/js cambió: ajusta los rangos en este script."
        )


def main() -> None:
    css_vars = _lineas(WEB / "dashboard.css", *CSS_VARS)
    css_factura = _lineas(WEB / "dashboard.css", *CSS_FACTURA)
    js_factura = _lineas(WEB / "dashboard.js", *JS_FACTURA)

    _verificar(css_vars, "--azul-oscuro")
    css_vars = _reemplazar_colores(css_vars, COLORES_FACTURA)
    _verificar(css_factura, ".factura-hoja", ".factura-productos", ".factura-legal")
    _verificar(js_factura, "function hojaFactura", "function hojaAbono", "function repartirEnHojas")

    DESTINO.mkdir(parents=True, exist_ok=True)

    (DESTINO / "factura.css").write_text(
        "/* GENERADO por scripts/extraer_plantilla_factura.py — no editar a mano. */\n"
        "* { box-sizing: border-box; }\n"
        "html, body { margin: 0; padding: 0; background: #fff; }\n"
        "@page { size: letter; margin: 0; }\n"
        f":root {{\n{_solo_reglas(css_vars)}\n}}\n\n"
        f"{css_factura}\n",
        encoding="utf-8",
    )

    (DESTINO / "factura.js").write_text(
        "/* GENERADO por scripts/extraer_plantilla_factura.py — no editar a mano. */\n"
        "(function () {\n"
        '  "use strict";\n\n'
        f"{js_factura}\n\n"
        "  // Punto de entrada para el motor de impresión de Python.\n"
        "  window.__render_factura = function (datos) {\n"
        '    var cont = document.getElementById("area");\n'
        '    if (datos.tipo_documento === "abono") {\n'
        "      cont.innerHTML = hojaAbono(datos);\n"
        "      return;\n"
        "    }\n"
        "    var hojas = repartirEnHojas(datos.items);\n"
        "    cont.innerHTML = hojas\n"
        "      .map(function (items, i) { return hojaFactura(datos, items, i, hojas.length); })\n"
        '      .join("");\n'
        "  };\n"
        "})();\n",
        encoding="utf-8",
    )

    (DESTINO / "factura.html").write_text(
        "<!doctype html>\n"
        '<html lang="es"><head><meta charset="utf-8">\n'
        '<link rel="stylesheet" href="factura.css">\n'
        '<script src="factura_logo.js"></script>\n'
        '<script src="factura.js" defer></script>\n'
        "</head><body><div id=\"area\"></div></body></html>\n",
        encoding="utf-8",
    )

    shutil.copy2(WEB / "factura_logo.js", DESTINO / "factura_logo.js")

    print("Listo. Plantilla en", DESTINO)
    for f in sorted(DESTINO.iterdir()):
        print(f"  {f.name:20} {f.stat().st_size:>8} bytes")


def _reemplazar_colores(bloque_root: str, colores: dict[str, str]) -> str:
    """Cambia el valor de cada `--var: ...;` que esté en `colores`, dejando el
    resto del bloque igual."""
    salida = []
    for linea in bloque_root.splitlines():
        s = linea.strip()
        for nombre, valor in colores.items():
            if s.startswith(f"{nombre}:"):
                sangria = linea[: len(linea) - len(linea.lstrip())]
                linea = f"{sangria}{nombre}: {valor};"
                break
        salida.append(linea)
    return "\n".join(salida)


def _solo_reglas(bloque_root: str) -> str:
    """De `:root { --a: x; --b: y; }` deja solo las líneas `--a: x;`."""
    dentro = []
    for linea in bloque_root.splitlines():
        s = linea.strip()
        if s.startswith("--"):
            dentro.append("  " + s)
    return "\n".join(dentro)


if __name__ == "__main__":
    main()
