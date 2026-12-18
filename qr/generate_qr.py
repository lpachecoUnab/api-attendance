"""Genera el código QR que el docente escanea para marcar asistencia en una sede.

El QR contiene **solo el código de la sede** (`unit_code`), que es lo que la app
envía a `POST /api/v1/attendances`. El nombre de la sede no va dentro del QR:
se imprime como rótulo debajo, para que la persona sepa qué sede está escaneando.
La geocerca (latitud, longitud, radio) tampoco va en el QR: vive en la tabla
`units` y el servidor la usa para validar la posición GPS del teléfono.

Uso (desde la raíz del proyecto; `segno` y `pillow` no son dependencias de la API):

    uv run --no-project --with segno --with pillow python qr/generate_qr.py --code 0001 --name MONTERIA

`--no-project` evita sincronizar el entorno de la API: el script no la necesita.
"""

import argparse
import io
from pathlib import Path

import segno
from PIL import Image, ImageDraw, ImageFont

# Carpeta donde se guardan los QR: la misma del script (`qr/` en la raíz).
OUTPUT_DIR = Path(__file__).resolve().parent

# El campo `unit_code` de la API admite como máximo 10 caracteres
# (`UnitCode` en app/modules/attendances/schemas.py); se valida aquí para no
# imprimir un QR que la API rechazaría con 422.
MAX_UNIT_CODE_LENGTH = 10


def parse_args() -> argparse.Namespace:
    """Lee el código y el nombre de la sede desde la línea de comandos."""
    parser = argparse.ArgumentParser(description="Genera el QR de una sede")
    parser.add_argument("--code", required=True, help="Código de la sede (unit_code), p. ej. 0001")
    parser.add_argument("--name", required=True, help="Nombre de la sede, p. ej. MONTERIA")
    return parser.parse_args()


def load_font(size: int) -> ImageFont.ImageFont:
    """Carga una fuente TrueType legible; si no existe, usa la fuente por defecto de Pillow."""
    # Arial viene con Windows; DejaVuSans suele estar en Linux.
    for candidate in ("arialbd.ttf", "arial.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def build_png(qr: segno.QRCode, label: str, path: Path) -> None:
    """Guarda el QR como PNG para imprimir, con el rótulo de la sede debajo."""
    # scale=20 → cada módulo mide 20 px: buena nitidez al imprimir en tamaño carta.
    buffer = io.BytesIO()
    qr.save(buffer, kind="png", scale=20, border=4)
    buffer.seek(0)
    qr_image = Image.open(buffer).convert("RGB")

    # Lienzo más alto que el QR para dejar espacio al rótulo.
    font = load_font(size=qr_image.width // 14)
    text_box = ImageDraw.Draw(qr_image).textbbox((0, 0), label, font=font)
    text_width = text_box[2] - text_box[0]
    text_height = text_box[3] - text_box[1]
    padding = text_height
    canvas = Image.new("RGB", (qr_image.width, qr_image.height + text_height + padding * 2), "white")
    canvas.paste(qr_image, (0, 0))

    # Rótulo centrado debajo del QR.
    draw = ImageDraw.Draw(canvas)
    draw.text(((canvas.width - text_width) / 2, qr_image.height + padding / 2), label, fill="black", font=font)
    canvas.save(path)


def main() -> None:
    args = parse_args()
    code = args.code.strip()
    name = args.name.strip().upper()

    # Rechaza códigos que la API no aceptaría como `unit_code`.
    if not code or len(code) > MAX_UNIT_CODE_LENGTH:
        raise SystemExit(f"El código debe tener entre 1 y {MAX_UNIT_CODE_LENGTH} caracteres")

    # Corrección de errores "H" (~30 %): el QR sigue leyéndose aunque esté algo sucio o dañado.
    qr = segno.make_qr(code, error="h")

    label = f"{code} es SEDE {name}"
    stem = f"sede_{code}_{name}"

    # PNG con rótulo, para imprimir y pegar en la sede.
    png_path = OUTPUT_DIR / f"{stem}.png"
    build_png(qr, label, png_path)

    # SVG vectorial (solo el QR): se puede ampliar sin perder calidad.
    svg_path = OUTPUT_DIR / f"{stem}.svg"
    qr.save(svg_path, scale=10, border=4)

    print(f"Contenido del QR: {code!r}")
    print(f"Generado: {png_path}")
    print(f"Generado: {svg_path}")


if __name__ == "__main__":
    main()
