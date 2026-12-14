"""Codificador de GIF da página (firmware/www/index.html), rodado no node e conferido com o Pillow."""
import io
import json
import random
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from PIL import Image

PAGE = Path(__file__).resolve().parent.parent / "firmware" / "www" / "index.html"
DRIVER = """
const fs = require("fs");
const [raw, w, h, delays, out] = [fs.readFileSync(process.argv[2]), +process.argv[3], +process.argv[4],
  process.argv[5].split(",").map(Number), process.argv[6]];
const size = w * h * 4;
const frames = delays.map((delay, i) => ({ rgba: new Uint8ClampedArray(raw.buffer, raw.byteOffset + i * size, size), delay }));
fs.writeFileSync(out, encodeGif(frames, w, h));
"""
REDUCE_DRIVER = """
const fs = require("fs");
reduceGif(new Uint8Array(fs.readFileSync(process.argv[2])), +process.argv[3]).then(r => {
  fs.writeFileSync(process.argv[4] + ".json", JSON.stringify({ w: r.w, h: r.h, delays: r.frames.map(f => f.delay) }));
  fs.writeFileSync(process.argv[4], Buffer.concat(r.frames.map(f => Buffer.from(f.rgba.buffer, f.rgba.byteOffset, f.rgba.byteLength))));
}, e => { process.stderr.write(e.message); process.exit(3); });
"""


class PageError(Exception):
    pass


def page_block():
    block = re.search(r"// ---- gif-reduce:start(.*?)// ---- gif-reduce:end", PAGE.read_text(), re.S)
    if not block:
        raise AssertionError("bloco gif-reduce não encontrado na página")
    return block.group(1)


def reduce(data, size=240):
    """Roda o reduceGif da página sobre os bytes de um GIF; devolve (w, h, quadros RGB, tempos)."""
    with tempfile.TemporaryDirectory() as tmp:
        src, out, script = (os.path.join(tmp, n) for n in ("in.gif", "frames.raw", "run.js"))
        with open(src, "wb") as f:
            f.write(data)
        with open(script, "w") as f:
            f.write(page_block() + REDUCE_DRIVER)
        run = subprocess.run(["node", script, src, str(size), out], capture_output=True, text=True, timeout=120)
        if run.returncode == 3:
            raise PageError(run.stderr)
        if run.returncode:
            raise AssertionError(run.stderr)
        with open(out + ".json") as f:
            meta = json.load(f)
        with open(out, "rb") as f:
            raw = f.read()
    w, h, n = meta["w"], meta["h"], len(meta["delays"])
    frames = [Image.frombytes("RGBA", (w, h), raw[i * w * h * 4:(i + 1) * w * h * 4]).convert("RGB") for i in range(n)]
    return w, h, frames, meta["delays"]


def pillow_reference(data, size=240):
    """Como o clock_api.py: cada quadro composto pelo Pillow sobre fundo preto e reduzido pela média (BOX)."""
    img = Image.open(io.BytesIO(data))
    k = size / max(img.size)
    new = (max(1, round(img.width * k)), max(1, round(img.height * k)))
    out = []
    for i in range(img.n_frames):
        img.seek(i)
        black = Image.new("RGBA", img.size, (0, 0, 0, 255))
        out.append(Image.alpha_composite(black, img.convert("RGBA")).convert("RGB").resize(new, Image.BOX))
    return out


def first_image_flags(data):
    """Byte de sinalizadores do primeiro quadro (0x40 = entrelaçado), pulando paleta e extensões."""
    p = 13 + (3 << ((data[10] & 7) + 1) if data[10] & 0x80 else 0)
    while data[p] == 0x21:
        p += 2
        while data[p]:
            p += data[p] + 1
        p += 1
    assert data[p] == 0x2C
    return data[p + 9]


def tricky_gif():
    """480x480 com o que um GIF da internet traz: transparência, quadros parciais e descartes 1, 2 e 3."""
    base = Image.new("RGBA", (480, 480), (30, 60, 120, 255))
    base.paste((200, 40, 40, 255), (40, 40, 200, 200))
    frames = [base]
    for k in range(1, 5):
        f = Image.new("RGBA", (480, 480), (0, 0, 0, 0))
        f.paste((40, 200, 40, 255), (100 + 40 * k, 220, 180 + 40 * k, 300))
        f.paste((250, 220, 60, 255), (300, 40 * k, 340, 40 * k + 30))
        frames.append(f)
    b = io.BytesIO()
    frames[0].save(b, "GIF", save_all=True, append_images=frames[1:], duration=[80, 90, 100, 110, 120],
                   disposal=[1, 2, 3, 1, 2], loop=0)
    return b.getvalue()


def encode(frames, delays):
    """Roda o encodeGif da página com quadros RGB do Pillow e devolve os bytes do GIF."""
    block = page_block()
    w, h = frames[0].size
    with tempfile.TemporaryDirectory() as tmp:
        raw, out, script = (os.path.join(tmp, n) for n in ("frames.raw", "out.gif", "run.js"))
        with open(raw, "wb") as f:
            for frame in frames:
                f.write(frame.convert("RGBA").tobytes())
        with open(script, "w") as f:
            f.write(block + DRIVER)
        subprocess.run(["node", script, raw, str(w), str(h), ",".join(map(str, delays)), out], check=True, timeout=60)
        with open(out, "rb") as f:
            return f.read()


def decoded(data):
    img = Image.open(io.BytesIO(data))
    frames, durations = [], []
    for i in range(img.n_frames):
        img.seek(i)
        frames.append(img.convert("RGB"))
        durations.append(img.info["duration"])
    return img.size, frames, durations


def worst(a, b):
    return max(max(abs(x - y) for x, y in zip(p, q)) for p, q in zip(a.getdata(), b.getdata()))


def moving_square(k):
    img = Image.new("RGB", (240, 240), (30, 60, 120))
    img.paste((200, 180, 40), (120, 0, 240, 240))
    img.paste((230, 40, 40), (10 + 30 * k, 100, 50 + 30 * k, 140))
    return img


@unittest.skipUnless(shutil.which("node"), "sem node no PATH")
class PageGifEncoderTests(unittest.TestCase):
    def test_encode_gif_round_trip(self):
        source = [moving_square(k) for k in range(6)]

        data = encode(source, [120] * 6)

        size, frames, durations = decoded(data)
        self.assertEqual((240, 240), size)
        self.assertEqual([120] * 6, durations)
        for want, got in zip(source, frames):
            self.assertLess(worst(want, got), 24)
        self.assertLess(len(data), 6 * 240 * 240)

    def test_encode_gif_unchanged_pixels_cost_almost_nothing(self):
        # fundo parado e cheio de detalhe, com mudanças nos dois cantos: o retângulo da mudança é a tela toda
        rng = random.Random(7)
        noise = Image.new("RGB", (240, 240))
        noise.putdata([(rng.randrange(0, 256, 4), rng.randrange(0, 256, 4), 90) for _ in range(240 * 240)])
        source = []
        for k in range(6):
            frame = noise.copy()
            frame.paste((255, 255, 255), (k * 4, 0, k * 4 + 8, 8))
            frame.paste((255, 255, 255), (232 - k * 4, 232, 240 - k * 4, 240))
            source.append(frame)

        data = encode(source, [100] * 6)

        _, frames, _ = decoded(data)
        for want, got in zip(source, frames):
            self.assertLess(worst(want, got), 24)
        self.assertLess(len(data), len(encode(source[:1], [100])) * 1.5)

    def test_reduce_gif_composes_like_pillow(self):
        data = tricky_gif()

        w, h, frames, delays = reduce(data)

        self.assertEqual((240, 240), (w, h))
        self.assertEqual([80, 90, 100, 110, 120], delays)
        for want, got in zip(pillow_reference(data), frames, strict=True):
            self.assertLessEqual(worst(want, got), 2)

    def test_reduce_gif_reads_interlaced_rows(self):
        img = Image.new("RGB", (480, 480))
        for y in range(0, 480, 2):
            img.paste(((y * 7) % 256, (y * 3) % 256, 200 - y % 200), (0, y, 480, y + 2))
        b = io.BytesIO()
        img.save(b, "GIF")  # um quadro só: o Pillow grava entrelaçado
        data = b.getvalue()
        self.assertTrue(first_image_flags(data) & 0x40)

        _, _, frames, _ = reduce(data)

        self.assertLessEqual(worst(pillow_reference(data)[0], frames[0]), 2)

    def test_reduce_gif_keeps_proportion(self):
        frames = [Image.new("RGB", (480, 292), c) for c in ((200, 0, 0), (0, 0, 200))]
        b = io.BytesIO()
        frames[0].save(b, "GIF", save_all=True, append_images=frames[1:], duration=100, loop=0)

        w, h, got, _ = reduce(b.getvalue())

        self.assertEqual((240, 146), (w, h))
        self.assertEqual((0, 0, 200), got[1].getpixel((120, 73)))

    def test_reduce_gif_tiny_delay_plays_like_browsers(self):
        frames = [Image.new("RGB", (480, 480), c) for c in ((200, 0, 0), (0, 0, 200))]
        b = io.BytesIO()
        frames[0].save(b, "GIF", save_all=True, append_images=frames[1:], duration=0, loop=0)

        self.assertEqual([100, 100], reduce(b.getvalue())[3])

    def test_reduce_gif_rejects_broken_file(self):
        data = tricky_gif()

        with self.assertRaisesRegex(PageError, "não consegui ler"):
            reduce(data[: len(data) // 3])

    def test_reduce_gif_refuses_more_than_300_frames(self):
        frames = [Image.new("RGB", (16, 16), (k % 256, 0, 0)) for k in range(301)]
        b = io.BytesIO()
        frames[0].save(b, "GIF", save_all=True, append_images=frames[1:], duration=50, loop=0)

        with self.assertRaisesRegex(PageError, "300 quadros"):
            reduce(b.getvalue(), size=8)

    def test_encode_gif_merges_identical_frames(self):
        frame = moving_square(0)

        size, frames, durations = decoded(encode([frame, frame.copy(), frame.copy()], [100, 100, 100]))

        self.assertEqual([300], durations)


if __name__ == "__main__":
    unittest.main()
