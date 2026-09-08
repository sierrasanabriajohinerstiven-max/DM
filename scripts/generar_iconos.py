"""De UNA imagen fuente saca todos los archivos de logo que usa la aplicación.

    python scripts\\generar_iconos.py [ruta_a_la_fuente]

Sin argumento, busca la fuente en este orden:
    ..\\DM\\logo.png   ·   ..\\DM\\logo.jpg   ·   assets\\logo_fuente.png

PRODUCE
-------
    assets/icono.ico          icono de ventana / barra de tareas / instalador
                              (16, 24, 32, 48, 64, 128, 256 px en un solo .ico)
    assets/icono.png          el mismo, 256 px, para donde no sirve .ico
    assets/logo_app.png       512 px, para el login y encabezados dentro de la app
    assets/logo_factura.png   para el membrete de la factura (papel BLANCO): el
                              emblema central recortado en un círculo (los
                              adornos de las esquinas quedan fuera). Se ve como
                              una insignia redonda sobre la hoja.
    assets/web/factura_logo.js  el mismo, embebido en base64 para la plantilla
                                de la factura (que corre en un WebView).

Pillow es dependencia SOLO de desarrollo: no entra al ejecutable (ver Stith.spec,
que excluye PIL a propósito).
"""

from __future__ import annotations

import base64
import io
import sys
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFilter
except ImportError:
    raise SystemExit(
        "Falta Pillow. Instálalo en el entorno de desarrollo:\n"
        "  venv\\Scripts\\python -m pip install pillow"
    )

RAIZ = Path(__file__).resolve().parent.parent
ASSETS = RAIZ / "assets"
CANDIDATOS_FUENTE = [
    RAIZ.parent / "DM" / "logo.png",
    RAIZ.parent / "DM" / "logo.jpg",
    ASSETS / "logo_fuente.png",
]

TAMANOS_ICO = [16, 24, 32, 48, 64, 128, 256]


def _buscar_fuente() -> Path:
    if len(sys.argv) > 1:
        ruta = Path(sys.argv[1])
        if not ruta.exists():
            raise SystemExit(f"No existe: {ruta}")
        return ruta
    for c in CANDIDATOS_FUENTE:
        if c.exists():
            return c
    raise SystemExit(
        "No encontré la imagen fuente. Déjala en ..\\DM\\logo.png o pásala como "
        "argumento:\n  python scripts\\generar_iconos.py C:\\ruta\\al\\logo.png"
    )


def _cuadrada(img: Image.Image) -> Image.Image:
    """Recorta al cuadrado central si no lo es ya."""
    if img.width == img.height:
        return img
    lado = min(img.width, img.height)
    izq = (img.width - lado) // 2
    arr = (img.height - lado) // 2
    return img.crop((izq, arr, izq + lado, arr + lado))


def _insignia_redonda(fuente: Image.Image) -> Image.Image:
    """El emblema central en un círculo, sobre transparente.

    El logo DM trae fondo oscuro y adornos en las esquinas. Separar el emblema
    del fondo píxel a píxel deja bordes sucios (el anillo metálico es casi tan
    oscuro como el fondo). Recortar en círculo es limpio: los adornos quedan
    fuera y sobre papel blanco se ve como una insignia."""
    w, h = fuente.size
    lado = int(min(w, h) * 0.80)                     # deja fuera las esquinas
    izq, arr = (w - lado) // 2, (h - lado) // 2
    grande = 1200
    em = fuente.crop((izq, arr, izq + lado, arr + lado)).resize(
        (grande, grande), Image.LANCZOS).convert("RGBA")

    mascara = Image.new("L", (grande, grande), 0)
    m = int(grande * 0.015)
    ImageDraw.Draw(mascara).ellipse((m, m, grande - m, grande - m), fill=255)
    mascara = mascara.filter(ImageFilter.GaussianBlur(grande * 0.006))
    em.putalpha(mascara)
    return em.resize((620, 620), Image.LANCZOS)


def main() -> None:
    fuente = _buscar_fuente()
    print(f"Fuente: {fuente}")
    ASSETS.mkdir(exist_ok=True)

    base = _cuadrada(Image.open(fuente).convert("RGBA"))
    print(f"  {base.width}x{base.height}")

    # --- icono.ico (varios tamaños) + icono.png ---
    base.save(ASSETS / "icono.ico", sizes=[(s, s) for s in TAMANOS_ICO])
    base.resize((256, 256), Image.LANCZOS).save(ASSETS / "icono.png")
    print("  icono.ico + icono.png")

    # --- logo_app.png ---
    base.resize((512, 512), Image.LANCZOS).save(ASSETS / "logo_app.png")
    print("  logo_app.png (512)")

    # --- logo_factura.png + factura_logo.js (insignia redonda, papel blanco) ---
    factura = _insignia_redonda(base)
    factura.save(ASSETS / "logo_factura.png")
    print("  logo_factura.png (insignia redonda)")

    buf = io.BytesIO()
    factura.save(buf, format="PNG")
    datos = base64.b64encode(buf.getvalue()).decode("ascii")
    (ASSETS / "web" / "factura_logo.js").write_text(
        "/* Logo de la factura embebido (generado por scripts/generar_iconos.py). */\n"
        f'window.FACTURA_LOGO_DATAURI = "data:image/png;base64,{datos}";\n',
        encoding="utf-8",
    )
    print("  web/factura_logo.js (base64)")

    print("\nListo. Vuelve a correr scripts/extraer_plantilla_factura.py y, cuando "
          "estés conforme, regenera el instalador.")


if __name__ == "__main__":
    main()
