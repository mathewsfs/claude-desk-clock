#!/usr/bin/env python3
"""Gera um cartão 240x240 e mostra no relógio por cima de tudo (como o cartão do Claude) por CARD_SECONDS."""
import datetime
import io
import sys

from PIL import Image, ImageDraw, ImageFont

import clock_api

SIZE = 240
CARD_SECONDS = 60
FONT_PATHS = [
    "/usr/share/fonts/google-noto/NotoSans-Bold.ttf",
    "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/liberation-sans/LiberationSans-Bold.ttf",
]


def load_font(size):
    for path in FONT_PATHS:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def render_card(title, lines, accent=(52, 199, 89)):
    """Cartão simples: título no topo, até 3 linhas de texto, hora no rodapé."""
    img = Image.new("RGB", (SIZE, SIZE), (12, 18, 32))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((6, 6, SIZE - 7, SIZE - 7), radius=16, outline=accent, width=3)
    draw.text((SIZE // 2, 40), title, font=load_font(28), fill=accent, anchor="mm")
    y = 90
    for line in lines[:3]:
        draw.text((SIZE // 2, y), line, font=load_font(20), fill=(230, 230, 230), anchor="mm")
        y += 34
    stamp = datetime.datetime.now().strftime("%H:%M")
    draw.text((SIZE // 2, SIZE - 32), stamp, font=load_font(18), fill=(150, 160, 180), anchor="mm")
    return img


def push(img, seconds=CARD_SECONDS):
    buf = io.BytesIO()
    img.save(buf, "GIF")
    return clock_api.card_put(buf.getvalue(), seconds)


def main(argv):
    title = argv[0] if argv else "Olá"
    lines = argv[1:] or ["cartão de exemplo", "gerado no PC"]
    img = render_card(title, lines)
    img.save("cards/last_card.jpg", "JPEG", quality=80)
    shown = push(img)
    print(f"na tela por {shown['card_ttl_s']} s")
    return 0 if shown["card_ttl_s"] > 0 else 1  # a tela troca no laço seguinte; a validade já vale


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
