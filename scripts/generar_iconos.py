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
    assets/logo_factura.png   para el membrete de la factura (papel BLANCO): se le
                              quita el fondo casi negro para que no salga un
                              recuadro negro sobre la hoja

Pillow es dependencia SOLO de desarrollo: no entra al ejecutable (ver Stith.spec,
que excluye PIL a propósito).
"""

from __future__ import annotations

import sys
from pathlib import Path

try:
    from PIL import Image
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

# Un pixel se vuelve transparente si sus tres canales están por debajo de esto.
# El fondo del logo DM es negro puro (#000000) que sube a #001030 en los bordes.
UMBRAL_FONDO = 42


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


def _sin_fondo_oscuro(img: Image.Image, umbral: int = UMBRAL_FONDO) -> Image.Image:
    """Vuelve transparente el fondo casi negro. Para el logo sobre papel blanco.

    Además difumina el borde: un pixel entre el fondo y la figura se vuelve
    semitransparente en proporción a lo oscuro que sea, así no queda un halo
    negro dentado."""
    img = img.convert("RGBA")
    pixeles = img.load()
    for y in range(img.height):
        for x in range(img.width):
            r, g, b, a = pixeles[x, y]
            brillo = max(r, g, b)
            if brillo <= umbral:
                pixeles[x, y] = (r, g, b, 0)
            elif brillo < umbral * 3:
                factor = (brillo - umbral) / (umbral * 2)
                pixeles[x, y] = (r, g, b, int(a * factor))
    return img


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

    # --- logo_factura.png (fondo transparente, para papel blanco) ---
    # Se reduce ANTES de recorrer los pixeles: sobre 1254x1254 en Python puro
    # tardaría demasiado.
    factura = _sin_fondo_oscuro(base.resize((600, 600), Image.LANCZOS))
    factura.save(ASSETS / "logo_factura.png")
    print("  logo_factura.png (fondo quitado)")

    print("\nListo. Revisa assets/ y vuelve a generar el instalador cuando estés conforme.")


if __name__ == "__main__":
    main()
