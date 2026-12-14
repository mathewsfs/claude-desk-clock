import io
import os
import sys
import unittest

from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import clock_api  # noqa: E402


def make_gif(size, durations):
    frames = [Image.new("RGB", size, (40 * i, 100, 200)) for i in range(len(durations))]
    buf = io.BytesIO()
    frames[0].save(buf, "GIF", save_all=True, append_images=frames[1:], duration=durations, loop=0)
    return buf.getvalue()


def frame_info(data):
    img = Image.open(io.BytesIO(data))
    durations = []
    for i in range(img.n_frames):
        img.seek(i)
        durations.append(img.info["duration"])
    return img.size, durations


class FitGifTests(unittest.TestCase):
    def test_fit_gif_keeps_small_gif_untouched(self):
        data = make_gif((240, 200), [100, 200])
        self.assertEqual(data, clock_api.fit_gif(data))

    def test_fit_gif_shrinks_big_animated_gif(self):
        data = make_gif((480, 320), [100, 200, 300])
        size, durations = frame_info(clock_api.fit_gif(data))
        self.assertEqual((240, 160), size)
        self.assertEqual([100, 200, 300], durations)

    def test_fit_gif_transparent_background_becomes_black(self):
        # sticker com fundo transparente e índice de fundo colorido: o relógio pintava o fundo com essa cor
        frames = []
        for color in [(214, 32, 32, 255), (32, 171, 64, 255)] * 2:
            frame = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
            frame.paste(color, (156, 156, 356, 356))
            frames.append(frame)
        buf = io.BytesIO()
        frames[0].save(buf, "GIF", save_all=True, append_images=frames[1:], duration=100, loop=0, background=3)
        out = Image.open(io.BytesIO(clock_api.fit_gif(buf.getvalue())))
        self.assertNotIn("transparency", out.info)
        for i in range(out.n_frames):
            out.seek(i)
            self.assertNotEqual(2, out.disposal_method)
            self.assertEqual((0, 0, 0), out.convert("RGB").getpixel((2, 2)))

    def test_fit_gif_does_not_grow_rich_animation(self):
        # muitas cores e só um pouco muda por quadro, como um GIF de "código caindo": reduzido para 1/4 da área,
        # não pode sair maior que o original (com paleta por quadro e pontilhado saía ~3x maior e não cabia)
        import random
        rnd = random.Random(7)
        palette = [rnd.randrange(256) for _ in range(200 * 3)]
        blocks = [[rnd.randrange(200) for _ in range(60)] for _ in range(60)]
        frames = []
        for _ in range(12):
            for _ in range(180):
                blocks[rnd.randrange(60)][rnd.randrange(60)] = rnd.randrange(200)
            img = Image.new("P", (480, 480))
            img.putpalette(palette)
            img.putdata([blocks[y // 8][x // 8] for y in range(480) for x in range(480)])
            frames.append(img)
        buf = io.BytesIO()
        frames[0].save(buf, "GIF", save_all=True, append_images=frames[1:], duration=80, loop=0)
        src = buf.getvalue()

        out = clock_api.fit_gif(src)

        self.assertEqual(((240, 240), [80] * 12), frame_info(out))
        self.assertLessEqual(len(out), len(src))

    def test_fit_gif_rejects_non_gif(self):
        buf = io.BytesIO()
        Image.new("RGB", (10, 10)).save(buf, "PNG")
        with self.assertRaises(ValueError):
            clock_api.fit_gif(buf.getvalue())


if __name__ == "__main__":
    unittest.main()
