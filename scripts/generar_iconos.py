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


def _insignia_tarjeta(fuente: Image.Image) -> Image.Image:
    """El emblema (recortado en círculo) sobre una tarjeta blanca redondeada
    con borde azul y una sombra suave.

    El logo DM es azul brillante sobre fondo casi negro: tal cual, en papel
    blanco sale como un cuadro oscuro. En la tarjeta blanca queda enmarcado y
    "asentado" en la hoja, sin perder el diseño 3D. (Recortar el fondo píxel a
    píxel no sirve: el anillo metálico es casi tan oscuro como el fondo.)"""
    w, h = fuente.size
    lado = int(min(w, h) * 0.80)                     # deja fuera las esquinas
    izq, arr = (w - lado) // 2, (h - lado) // 2
    G = 1000
    em = fuente.crop((izq, arr, izq + lado, arr + lado)).resize(
        (G, G), Image.LANCZOS).convert("RGBA")
    disco = Image.new("L", (G, G), 0)
    ImageDraw.Draw(disco).ellipse((6, 6, G - 6, G - 6), fill=255)
    disco = disco.filter(ImageFilter.GaussianBlur(G * 0.004))
    em.putalpha(disco)

    S = 1180                                          # lienzo con aire para la sombra
    marg = 70
    card = S - 2 * marg
    radio = int(card * 0.16)
    lienzo = Image.new("RGBA", (S, S), (0, 0, 0, 0))

    sombra = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(sombra).rounded_rectangle(
        (marg + 10, marg + 20, S - marg + 6, S - marg + 16),
        radius=radio, fill=(24, 40, 78, 105))
    sombra = sombra.filter(ImageFilter.GaussianBlur(22))
    lienzo.alpha_composite(sombra)

    tarjeta = Image.new("RGBA", (card, card), (0, 0, 0, 0))
    ImageDraw.Draw(tarjeta).rounded_rectangle(
        (0, 0, card - 1, card - 1), radius=radio,
        fill=(255, 255, 255, 255), outline=(46, 125, 255, 255),
        width=max(6, card // 90))
    pad = int(card * 0.11)
    tarjeta.alpha_composite(em.resize((card - 2 * pad, card - 2 * pad), Image.LANCZOS),
                            (pad, pad))
    recorte = Image.new("L", (card, card), 0)
    ImageDraw.Draw(recorte).rounded_rectangle((0, 0, card - 1, card - 1), radius=radio, fill=255)
    tarjeta.putalpha(recorte)
    lienzo.alpha_composite(tarjeta, (marg, marg))

    return lienzo.resize((680, 680), Image.LANCZOS)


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

    # --- logo_factura.png + factura_logo.js (tarjeta blanca, papel BLANCO) ---
    factura = _insignia_tarjeta(base)
    factura.save(ASSETS / "logo_factura.png")
    print("  logo_factura.png (tarjeta blanca)")

    # --- logo_emblema.png: el emblema recortado en círculo, para marcas de agua ---
    w0, h0 = base.size
    l0 = int(min(w0, h0) * 0.80)
    i0, a0 = (w0 - l0) // 2, (h0 - l0) // 2
    emb = base.crop((i0, a0, i0 + l0, a0 + l0)).resize((620, 620), Image.LANCZOS).convert("RGBA")
    mk = Image.new("L", (620, 620), 0)
    ImageDraw.Draw(mk).ellipse((4, 4, 616, 616), fill=255)
    emb.putalpha(mk.filter(ImageFilter.GaussianBlur(2)))
    emb.save(ASSETS / "logo_emblema.png")
    print("  logo_emblema.png (círculo, para marca de agua)")

    def _datauri(img: Image.Image) -> str:
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")

    js = (
        "/* Logos de la factura embebidos (generado por scripts/generar_iconos.py). */\n"
        f'window.FACTURA_LOGO_DATAURI = "{_datauri(factura)}";\n'
        f'window.FACTURA_EMBLEMA_DATAURI = "{_datauri(emb)}";\n'
    )
    for destino in (ASSETS / "web" / "factura_logo.js",
                    ASSETS / "factura" / "factura_logo.js"):
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(js, encoding="utf-8")
    print("  web/factura_logo.js + factura/factura_logo.js (base64)")

    print("\nListo. Cuando estés conforme, regenera el instalador.")


if __name__ == "__main__":
    main()
