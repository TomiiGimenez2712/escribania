"""Genera un ícono profesional de escritorio (.ico) para el Sistema de la Escribanía López."""

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ASSETS_DIR = Path(__file__).resolve().parent


def crear_icono() -> Path:
    size = 256
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Fondo redondeado azul notarial elegante
    draw.rounded_rectangle(
        [(12, 12), (size - 12, size - 12)],
        radius=48,
        fill=(23, 52, 87, 255),
        outline=(199, 160, 74, 255),
        width=8,
    )
    # Marco interior sutil dorado
    draw.rounded_rectangle(
        [(28, 28), (size - 28, size - 28)],
        radius=36,
        outline=(226, 198, 124, 180),
        width=3,
    )

    # Texto "EL" (Escribanía López) + "478" abajo
    try:
        font_big = ImageFont.truetype("georgia.ttf", 104)
        font_small = ImageFont.truetype("segoeuib.ttf", 34)
    except Exception:
        font_big = ImageFont.load_default()
        font_small = ImageFont.load_default()

    bbox = draw.textbbox((0, 0), "EL", font=font_big)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text(((size - tw) / 2, 46), "EL", fill=(255, 255, 255, 255), font=font_big)

    # Línea dorada separadora
    draw.line([(68, 174), (size - 68, 174)], fill=(214, 176, 92, 255), width=4)

    bbox2 = draw.textbbox((0, 0), "REG. 478", font=font_small)
    tw2 = bbox2[2] - bbox2[0]
    draw.text(((size - tw2) / 2, 186), "REG. 478", fill=(235, 212, 152, 255), font=font_small)

    out_ico = ASSETS_DIR / "escribania.ico"
    img.save(out_ico, format="ICO", sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
    return out_ico


if __name__ == "__main__":
    p = crear_icono()
    print(f"Ícono generado: {p}")
