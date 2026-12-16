#!/usr/bin/env python3
"""Cliente da API HTTP do firmware próprio do relógio (firmware/; desenho em docs/2026-12-14-firmware-proprio-design.md)."""
import base64
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

CLOCK_HOST = os.environ.get("CLOCK_HOST", "")  # IP do relógio na rede local
BASE_URL = f"http://{CLOCK_HOST}"
TIMEOUT = 10
UPLOAD_TIMEOUT = 60
SECRETS_H = Path(__file__).resolve().parent / "firmware" / "include" / "secrets.h"


class ClockError(Exception):
    """Resposta de erro do relógio: código HTTP e a mensagem que ele mandou."""

    def __init__(self, code, message):
        super().__init__(f"HTTP {code}: {message}")
        self.code = code
        self.message = message


def _request(method, path, params=None, body=None, headers=None, timeout=TIMEOUT):
    url = BASE_URL + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, data=body, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode()
    except urllib.error.HTTPError as exc:
        raise ClockError(exc.code, exc.read().decode(errors="replace").strip()) from None


def get(path, params=None):
    return _request("GET", path, params)


def get_json(path, params=None):
    return json.loads(get(path, params))


def _multipart(field, filename, data, content_type):
    boundary = uuid.uuid4().hex
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="{field}"; filename="{filename}"\r\n'
        f"Content-Type: {content_type}\r\n\r\n"
    ).encode() + data + f"\r\n--{boundary}--\r\n".encode()
    return body, f"multipart/form-data; boundary={boundary}"


def _upload(path, field, filename, data, content_type, params=None, headers=None):
    body, ctype = _multipart(field, filename, data, content_type)
    return _request("POST", path, params, body, {"Content-Type": ctype, **(headers or {})}, UPLOAD_TIMEOUT)


def status():
    return get_json("/status")


def card_put(data, ttl, urgent=False):
    """Mostra o GIF por cima de tudo por `ttl` segundos (renovar com card_keep).
    urgent: alguma sessão espera resposta (no modo "só quando precisar de você" só o urgente aparece)."""
    params = {"ttl": ttl, **({"urgent": 1} if urgent else {})}
    return json.loads(_upload("/card", "file", "card.gif", data, "image/gif", params))


def card_keep(ttl):
    """Renova o cartão; ClockError 404 se ele já venceu (aí é preciso reenviar)."""
    return get_json("/card/keep", {"ttl": ttl})


def card_clear():
    return get_json("/card/clear")


def gif_upload(name, data):
    return _upload("/gif/upload", "file", name, data, "image/gif")


def gif_list():
    return get_json("/gif/list")


def gif_delete(name):
    return get("/gif/delete", {"name": name})


def rotation_get():
    return get_json("/rotation")


def rotation_set(items):
    return _request("POST", "/rotation", body=json.dumps(items).encode(), headers={"Content-Type": "application/json"})


def settings(**values):
    """Chaves: brightness, night_brightness, night_start, night_end, city, gamma, mode, face, gif_fixed."""
    return get("/set", values)


def ota_credentials(path=SECRETS_H):
    text = Path(path).read_text()
    found = {}
    for key in ("OTA_USER", "OTA_PASS"):
        match = re.search(rf'^#define {key} "((?:[^"\\]|\\.)*)"$', text, re.M)
        if not match:
            raise ValueError(f"{key} não está em {path}")
        found[key] = re.sub(r"\\(.)", r"\1", match.group(1))
    return found["OTA_USER"], found["OTA_PASS"]


def _auth(user, password):
    if user is None or password is None:
        user, password = ota_credentials()
    return {"Authorization": "Basic " + base64.b64encode(f"{user}:{password}".encode()).decode()}


def ota(path, user=None, password=None):
    """Grava um firmware.bin pela rede. Sem usuário e senha, lê de firmware/include/secrets.h."""
    return _upload("/update", "firmware", Path(path).name, Path(path).read_bytes(), "application/octet-stream",
                   headers=_auth(user, password))


def www_upload(path, user=None, password=None):
    """Envia a página de configuração (firmware/www/index.html), com a mesma senha da OTA."""
    return _upload("/www/upload", "file", "index.html", Path(path).read_bytes(), "text/html",
                   headers=_auth(user, password))


def fit_gif(data, size=240):
    """GIF maior que size x size sai reduzido (proporção, quadros e tempos mantidos); menor volta igual."""
    import io

    from PIL import Image, ImageSequence

    img = Image.open(io.BytesIO(data))
    if img.format != "GIF":
        raise ValueError("não é GIF")
    if img.width <= size and img.height <= size:
        return data
    scale = size / max(img.width, img.height)
    new_size = (max(1, round(img.width * scale)), max(1, round(img.height * scale)))
    frames, durations = [], []
    black = Image.new("RGBA", new_size, (0, 0, 0, 255))
    for frame in ImageSequence.Iterator(img):
        # transparência vira preto: o relógio pintaria o fundo com a cor do índice de fundo do GIF original
        frames.append(Image.alpha_composite(black, frame.convert("RGBA").resize(new_size, Image.BOX)).convert("RGB"))
        durations.append(frame.info.get("duration", 100))
    # uma paleta só, tirada de até 8 quadros, e sem pontilhado: o que não muda entre quadros sai igual e comprime.
    # Paleta por quadro com pontilhado deixava o GIF reduzido maior que o original (e ele não cabia no relógio).
    picks = frames[:: max(1, len(frames) // 8)][:8]
    strip = Image.new("RGB", (new_size[0], new_size[1] * len(picks)))
    for i, frame in enumerate(picks):
        strip.paste(frame, (0, new_size[1] * i))
    palette = strip.quantize(255, method=Image.Quantize.MEDIANCUT)
    frames = [frame.quantize(palette=palette, dither=Image.Dither.NONE) for frame in frames]
    out = io.BytesIO()
    frames[0].save(out, "GIF", save_all=True, append_images=frames[1:], duration=durations, loop=0)
    return out.getvalue()


USAGE = """uso: clock_api.py COMANDO
  status                      estado do relógio
  gif list                    GIFs guardados
  gif add ARQUIVO [NOME]      envia um GIF para a biblioteca (maior que 240x240 é reduzido)
  gif del NOME                apaga um GIF
  rotation get                lista da rotação
  rotation set JSON           ex.: '[{"type":"gif","name":"x.gif","seconds":60},{"type":"weather","seconds":60}]'
  set CHAVE=VALOR ...         brightness, night_brightness, night_start, night_end, city, gamma, mode, face, gif_fixed
  card clear                  tira o cartão da tela
  ota ARQUIVO.bin             grava firmware pela rede
  www ARQUIVO.html            envia a página de configuração"""


def main(argv):
    if not argv:
        print(USAGE)
        return 1
    if not CLOCK_HOST:
        print("defina CLOCK_HOST com o IP do relógio, por exemplo: export CLOCK_HOST=192.168.1.50", file=sys.stderr)
        return 1
    cmd, *args = argv
    try:
        if cmd == "status":
            print(json.dumps(status(), indent=2, ensure_ascii=False))
        elif cmd == "gif" and args[:1] == ["list"]:
            print(json.dumps(gif_list(), indent=2))
        elif cmd == "gif" and args[:1] == ["add"] and len(args) in (2, 3):
            name = args[2] if len(args) == 3 else Path(args[1]).name
            print(gif_upload(name, fit_gif(Path(args[1]).read_bytes())))
        elif cmd == "gif" and args[:1] == ["del"] and len(args) == 2:
            print(gif_delete(args[1]))
        elif cmd == "rotation" and args == ["get"]:
            print(json.dumps(rotation_get(), indent=2))
        elif cmd == "rotation" and args[:1] == ["set"] and len(args) == 2:
            print(rotation_set(json.loads(args[1])))
        elif cmd == "set" and args and all("=" in a for a in args):
            print(settings(**dict(a.split("=", 1) for a in args)))
        elif cmd == "card" and args == ["clear"]:
            print(json.dumps(card_clear(), indent=2))
        elif cmd == "ota" and len(args) == 1:
            print(ota(args[0]))
        elif cmd == "www" and len(args) == 1:
            print(www_upload(args[0]))
        else:
            print(USAGE)
            return 1
    except ClockError as exc:
        print(f"relógio recusou: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
