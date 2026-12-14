"""Desenha o GIF 240x240 de status do Claude Code.

Dois modos: "cartão" quando algum terminal precisa de você (um destaque grande + os outros em linhas) e "lista"
no resto do tempo (barra do limite semanal, uma linha por terminal, barra de resumo com relógio). O mascote
(assets/clawd) entra no espaço que sobrar quando há poucos terminais.
"""
import glob
import io
import math
import os
import time

from PIL import Image, ImageDraw, ImageFont

import usage as usage_api

SIZE = 240
BG = (14, 14, 20)
PANEL = (30, 30, 40)
CHIP = (44, 44, 56)
WHITE = (235, 235, 240)
GRAY = (130, 135, 150)
DIM = (90, 95, 110)
ORANGE = (217, 119, 87)
GREEN = (52, 199, 89)
YELLOW = (255, 204, 0)
RED = (255, 69, 58)
BLUE = (100, 140, 255)

STATE_COLOR = {"working": ORANGE, "waiting": YELLOW, "done": GREEN, "idle": GRAY, "limit": RED}
HEADER = {"working": "TRABALHANDO", "waiting": "PRECISA DE VOCÊ", "done": "PRONTO", "idle": "LIVRE"}
FOOTER_VERB = {"working": "rodando", "waiting": "esperando", "done": "pronto", "idle": "livre"}
SUMMARY_WORD = {"working": "RODANDO", "waiting": "ESPERA", "done": "PRONTO", "idle": "LIVRE"}

FONT_FILES = {
    "bold": ["FiraCode-Bold.ttf", "NotoSansMono-Bold.ttf", "DejaVuSansMono-Bold.ttf", "LiberationMono-Bold.ttf"],
    "regular": ["FiraCode-Medium.ttf", "FiraCode-Regular.ttf", "NotoSansMono-Regular.ttf", "DejaVuSansMono.ttf", "LiberationMono-Regular.ttf"],
}
ASSET_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "clawd")
SOURCE_BLOCK = 20          # tamanho do pixel de arte nos GIFs de 480x440 do Mascot Studio
MAX_FRAMES = 30
MIN_FRAME_MS = 60
LIMIT_PCT = 90             # semanal acima disso troca o mascote pelo "quase no limite"
MASCOT_MIN_HEIGHT = 64     # só desenha o mascote se sobrar pelo menos isso

TOP_BAR_H = 30
BOTTOM_BAR_H = 30
ROW_H = 48
CARD_H = 140
CARD_ROW_H = 30
BOTTOM_BAR_TALL = 46           # barra de baixo com o mini mascote dentro (3+ terminais)

WEEKDAYS = ("seg", "ter", "qua", "qui", "sex", "sáb", "dom")

_font_cache = {}
_mascot_cache = {}


def font(size, weight="bold"):
    key = (size, weight)
    if key not in _font_cache:
        loaded = None
        for name in FONT_FILES[weight]:
            for path in glob.glob(f"/usr/share/fonts/**/{name}", recursive=True):
                try:
                    loaded = ImageFont.truetype(path, size)
                    break
                except OSError:
                    continue
            if loaded:
                break
        _font_cache[key] = loaded or ImageFont.load_default()
    return _font_cache[key]


def level_color(pct):
    if pct is None:
        return GRAY
    if pct >= 80:
        return RED
    if pct >= 50:
        return YELLOW
    return GREEN


def fit_text(draw, text, fnt, max_width):
    text = text or ""
    if draw.textlength(text, font=fnt) <= max_width:
        return text
    while text and draw.textlength(text + "…", font=fnt) > max_width:
        text = text[:-1]
    return text.rstrip() + "…"


NAME_STOPWORDS = {"a", "o", "as", "os", "e", "de", "do", "da", "dos", "das", "em", "no", "na", "nos", "nas",
                  "com", "para", "pra", "por", "um", "uma", "ao", "à", "the", "of", "and", "to", "for", "in", "on", "with"}


def compact_name(text):
    """Tira as palavras de ligação ("Instalação do servidor Jellyfin" -> "Instalação servidor Jellyfin")."""
    words = text.split()
    kept = words[:1] + [w for w in words[1:] if w.lower() not in NAME_STOPWORDS]
    return " ".join(kept)


def fit_name(draw, text, sizes, max_width, weight="bold"):
    """Nome de sessão: tenta tamanhos menores, depois sem palavras de ligação, e só então corta."""
    text = text or ""
    for candidate in dict.fromkeys((text, compact_name(text))):
        for size in sizes:
            if draw.textlength(candidate, font=font(size, weight)) <= max_width:
                return candidate, font(size, weight)
    fnt = font(sizes[-1], weight)
    return fit_text(draw, compact_name(text), fnt, max_width), fnt


def ago(seconds):
    seconds = int(seconds or 0)
    if seconds < 60:
        return "<1m"
    if seconds < 3600:
        return f"{seconds // 60}m"
    return f"{seconds // 3600}h{(seconds % 3600) // 60:02d}"


# ---------------------------------------------------------------- mascote

def _union_bbox(frames):
    box = None
    for frame in frames:
        b = frame.getbbox()
        if b is None:
            continue
        box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3]))
    return box or (0, 0, frames[0].width, frames[0].height)


def load_mascot(state):
    """Frames RGBA do mascote em tamanho de origem (recortados) e durações; a escala é feita na hora de desenhar."""
    if state in _mascot_cache:
        return _mascot_cache[state]
    path = os.path.join(ASSET_DIR, f"{state}.gif")
    if not os.path.exists(path):
        _mascot_cache[state] = None
        return None
    src = Image.open(path)
    raw, durations = [], []
    for index in range(src.n_frames):
        src.seek(index)
        raw.append(src.convert("RGBA"))
        durations.append(max(int(src.info.get("duration") or 100), MIN_FRAME_MS))
    step = max(1, math.ceil(len(raw) / MAX_FRAMES))
    if step > 1:
        raw = raw[::step]
        durations = [sum(durations[i:i + step]) for i in range(0, len(durations), step)]
    bbox = _union_bbox(raw)
    _mascot_cache[state] = (raw, durations, bbox)
    return _mascot_cache[state]


_scaled_cache = {}


def mascot_frame(state, index, box_w, box_h):
    """Frame do mascote escalado em múltiplo inteiro do pixel de arte para caber em box_w x box_h."""
    loaded = load_mascot(state)
    if not loaded:
        return None
    raw, _, bbox = loaded
    key = (state, box_w, box_h)
    if key not in _scaled_cache:
        blocks_w = (bbox[2] - bbox[0]) / SOURCE_BLOCK
        blocks_h = (bbox[3] - bbox[1]) / SOURCE_BLOCK
        k = int(min(box_w / blocks_w, box_h / blocks_h))
        frames = []
        for frame in raw:
            if k >= 3:
                scaled = frame.resize((frame.width * k // SOURCE_BLOCK, frame.height * k // SOURCE_BLOCK), Image.Resampling.NEAREST)
                crop = tuple(v * k // SOURCE_BLOCK for v in bbox)
            else:
                ratio = min(box_w / (bbox[2] - bbox[0]), box_h / (bbox[3] - bbox[1]))
                scaled = frame.resize((max(1, int(frame.width * ratio)), max(1, int(frame.height * ratio))), Image.Resampling.BOX)
                crop = tuple(int(v * ratio) for v in bbox)
            frames.append(scaled.crop(crop))
        _scaled_cache[key] = frames
    frames = _scaled_cache[key]
    return frames[index % len(frames)]


def paste_mascot(img, state, index, box):
    frame = mascot_frame(state, index, box[2] - box[0], box[3] - box[1])
    if frame is None:
        return
    x = box[0] + (box[2] - box[0] - frame.width) // 2
    y = box[1] + (box[3] - box[1] - frame.height) // 2
    img.paste(frame, (x, y), frame)


# ---------------------------------------------------------------- peças

def reset_label(resets_at, now):
    """Quando o limite semanal zera: "zera sáb", ou "zera 10h" se faltar menos de um dia."""
    epoch = usage_api.parse_reset(resets_at)
    if epoch is None or epoch <= now:
        return "semana"
    when = time.localtime(epoch)
    if epoch - now >= 24 * 60 * 60:
        return "zera " + WEEKDAYS[when.tm_wday]
    return f"zera {when.tm_hour}h" if when.tm_min == 0 else f"zera {when.tm_hour}h{when.tm_min:02d}"


def draw_usage_bar(draw, usage, now=None):
    """Barra de cima, só o limite semanal: zera sáb ▬▬▬▬▬▬▬ 21%."""
    draw.rectangle((0, 0, SIZE, TOP_BAR_H), fill=PANEL)
    week = (usage or {}).get("seven_day") or {}
    pct = week.get("pct")
    label = reset_label(week.get("resets_at"), time.time() if now is None else now)
    draw.text((8, 15), label, font=font(16, "regular"), fill=GRAY, anchor="lm")
    text = "--" if pct is None else f"{pct}%"
    draw.text((232, 15), text, font=font(16), fill=WHITE, anchor="rm")
    bar_left = 8 + draw.textlength(label, font=font(16, "regular")) + 10
    bar_right = 232 - draw.textlength("100%", font=font(16)) - 10
    draw.rounded_rectangle((bar_left, 11, bar_right, 19), radius=4, fill=CHIP)
    if pct:
        width = max(8, int((bar_right - bar_left) * min(pct, 100) / 100))
        draw.rounded_rectangle((bar_left, 11, bar_left + width, 19), radius=4, fill=level_color(pct))


def draw_bottom_bar(draw, summary_state, counts, clock, height=BOTTOM_BAR_H, text_left=24):
    """Barra de baixo: ● 2 RODANDO · 1 PRONTO   14:32. Com pouco espaço, vira bolinhas coloridas com número."""
    color = STATE_COLOR.get(summary_state, GRAY)
    tint = tuple(int(BG[i] * 0.55 + color[i] * 0.45 * 0.5) for i in range(3))
    top = SIZE - height
    mid = top + height // 2
    draw.rectangle((0, top, SIZE, SIZE), fill=tint)
    draw.text((232, mid), clock, font=font(16), fill=WHITE, anchor="rm")
    budget = 232 - draw.textlength(clock, font=font(16)) - 10 - text_left
    parts = [(state, counts.get(state, 0)) for state in ("waiting", "working", "done") if counts.get(state, 0)]
    if not parts:
        draw.ellipse((text_left - 14, mid - 4, text_left - 6, mid + 4), fill=color)
        draw.text((text_left, mid), fit_text(draw, "NENHUM TERMINAL", font(15), budget), font=font(15), fill=color, anchor="lm")
        return
    text = " · ".join(f"{n} {SUMMARY_WORD[state]}" for state, n in parts)
    if draw.textlength(text, font=font(15)) <= budget:
        draw.ellipse((text_left - 14, mid - 4, text_left - 6, mid + 4), fill=color)
        draw.text((text_left, mid), text, font=font(15), fill=color, anchor="lm")
        return
    x = text_left - 10
    for state, n in parts:
        draw.ellipse((x, mid - 5, x + 10, mid + 5), fill=STATE_COLOR[state])
        draw.text((x + 15, mid), str(n), font=font(17), fill=STATE_COLOR[state], anchor="lm")
        x += 15 + draw.textlength(str(n), font=font(17)) + 12


def draw_row(draw, y, session, right=SIZE - 10):
    """Linha da lista: ● nome      3m / atividade. `right` é a borda direita útil."""
    color = STATE_COLOR.get(session["state"], GRAY)
    draw.ellipse((10, y + 9, 19, y + 18), fill=color)
    when = ago(session.get("since"))
    draw.text((right, y + 13), when, font=font(16, "regular"), fill=GRAY, anchor="rm")
    name, name_font = fit_name(draw, session["name"], (20, 18, 17), right - 26 - draw.textlength(when, font=font(16, "regular")) - 8)
    draw.text((26, y + 13), name, font=name_font, fill=WHITE, anchor="lm")
    draw.text((26, y + 34), fit_text(draw, session.get("activity", ""), font(16, "regular"), right - 26), font=font(16, "regular"), fill=GRAY, anchor="lm")


def draw_card(draw, session):
    """Destaque do terminal urgente, no estilo: ● PRECISA DE VOCÊ / nome / motivo / [chip] / esperando há 2m."""
    state = session["state"]
    color = STATE_COLOR.get(state, GRAY)
    draw.ellipse((12, 11, 21, 20), fill=color)
    draw.text((27, 16), HEADER.get(state, state.upper()), font=font(16), fill=color, anchor="lm")
    name, name_font = fit_name(draw, session["name"], (29, 25, 22), 216)
    draw.text((12, 46), name, font=name_font, fill=WHITE, anchor="lm")
    reason = session.get("activity", "")
    if state == "working" and session.get("tool"):
        reason = "Rodando ferramenta"
    draw.text((12, 75), fit_text(draw, reason, font(17, "regular"), 216), font=font(17, "regular"), fill=color, anchor="lm")
    chip = None
    if session.get("tool"):
        chip = f"{session['tool']}: {session['detail']}" if session.get("detail") else session["tool"]
    elif session.get("prompt"):
        chip = f"> {session['prompt']}"
    if chip:
        chip = fit_text(draw, chip, font(16, "regular"), 212)
        width = draw.textlength(chip, font=font(16, "regular")) + 16
        draw.rounded_rectangle((12, 91, 12 + width, 117), radius=6, fill=CHIP)
        draw.text((20, 104), chip, font=font(16, "regular"), fill=WHITE, anchor="lm")
    draw.text((12, 131), f"{FOOTER_VERB.get(state, state)} há {ago(session.get('since'))}", font=font(15, "regular"), fill=DIM, anchor="lm")


def draw_card_row(draw, y, session):
    color = STATE_COLOR.get(session["state"], GRAY)
    draw.rounded_rectangle((12, y + 5, 15, y + CARD_ROW_H - 5), radius=1, fill=color)
    when = ago(session.get("since"))
    draw.text((230, y + CARD_ROW_H // 2), when, font=font(15, "regular"), fill=GRAY, anchor="rm")
    name, name_font = fit_name(draw, session["name"], (18, 16), 230 - 22 - draw.textlength(when, font=font(15, "regular")) - 8)
    draw.text((22, y + CARD_ROW_H // 2), name, font=name_font, fill=WHITE, anchor="lm")


# ---------------------------------------------------------------- composição

def visual_state(state, usage):
    week = (usage or {}).get("seven_day", {}).get("pct")
    if week is not None and week >= LIMIT_PCT and state in ("idle", "done"):
        return "limit"
    return state


def counts_of(sessions):
    counts = {"working": 0, "waiting": 0, "done": 0}
    for session in sessions or []:
        if session["state"] in counts:
            counts[session["state"]] += 1
    return counts


def draw_frame(state, usage, frame_index, sessions=None, clock=None):
    sessions = sessions or []
    clock = clock or time.strftime("%H:%M")
    img = Image.new("RGB", (SIZE, SIZE), BG)
    draw = ImageDraw.Draw(img)
    mascot_state = visual_state(state, usage)
    urgent = sessions and sessions[0]["state"] == "waiting"
    bar_h, bar_text_left = BOTTOM_BAR_H, 24
    if urgent:
        draw_card(draw, sessions[0])
        y = CARD_H + 2
        others = sessions[1:]
        limit = (SIZE - BOTTOM_BAR_H - y) // CARD_ROW_H
        for session in others[:limit]:
            draw_card_row(draw, y, session)
            y += CARD_ROW_H
        if len(others) > limit:
            draw.text((22, y + 8), f"+{len(others) - limit}", font=font(15, "regular"), fill=DIM, anchor="lm")
        if not others:
            paste_mascot(img, mascot_state, frame_index, (120, CARD_H - 10, SIZE - 4, SIZE - BOTTOM_BAR_H - 2))
    else:
        draw_usage_bar(draw, usage)
        y = TOP_BAR_H + 2
        mini = len(sessions) > 2
        if mini:
            bar_h, bar_text_left = BOTTOM_BAR_TALL, 70
        bottom = SIZE - bar_h
        limit = max(1, (bottom - y) // ROW_H)
        for session in sessions[:limit]:
            draw_row(draw, y, session)
            y += ROW_H
        if len(sessions) > limit:
            draw.text((26, y + 6), f"+{len(sessions) - limit}", font=font(15, "regular"), fill=DIM, anchor="lm")
        if not sessions:
            draw.text((120, TOP_BAR_H + 26), "nenhum terminal", font=font(18, "regular"), fill=GRAY, anchor="mm")
            paste_mascot(img, mascot_state, frame_index, (0, TOP_BAR_H + 44, SIZE, bottom - 4))
        elif not mini and bottom - y >= MASCOT_MIN_HEIGHT:
            paste_mascot(img, mascot_state, frame_index, (0, y, SIZE, bottom - 4))
    draw = ImageDraw.Draw(img)
    draw_bottom_bar(draw, state, counts_of(sessions), clock, bar_h, bar_text_left)
    if not urgent and len(sessions) > 2:
        paste_mascot(img, mascot_state, frame_index, (6, SIZE - bar_h + 3, 54, SIZE - 3))
    return img


def frame_plan(state, usage=None, sessions=None):
    """Durações (ms) dos frames: as do mascote quando ele aparece, senão um frame só."""
    loaded = load_mascot(visual_state(state, usage))
    if loaded and mascot_visible(sessions):
        return list(loaded[1])
    return [1000]


def mascot_visible(sessions):
    sessions = sessions or []
    if not sessions:
        return True
    if sessions[0]["state"] == "waiting":
        return len(sessions) == 1
    if len(sessions) > 2:
        return True  # mini mascote na barra de baixo
    used = TOP_BAR_H + 2 + ROW_H * len(sessions)
    return SIZE - BOTTOM_BAR_H - used >= MASCOT_MIN_HEIGHT


def render_gif(state, usage, sessions=None, clock=None):
    durations = frame_plan(state, usage, sessions)
    frames = [draw_frame(state, usage, i, sessions, clock).quantize(colors=64) for i in range(len(durations))]
    buf = io.BytesIO()
    frames[0].save(buf, "GIF", save_all=True, append_images=frames[1:], duration=durations, loop=0, optimize=True, disposal=1)
    return buf.getvalue()


if __name__ == "__main__":
    import sys

    sample = {"seven_day": {"pct": 21, "resets_at": time.time() + 3 * 24 * 60 * 60}}
    rows = [
        {"name": "landing-page", "state": "working", "tool": "Edit", "detail": "Hero.tsx", "activity": "Editando Hero.tsx", "since": 180},
        {"name": "worker", "state": "working", "tool": "Bash", "detail": "npm test", "activity": "Bash · npm test", "since": 20},
        {"name": "search-api", "state": "done", "tool": None, "detail": None, "activity": "Pronto", "since": 75},
    ]
    card = [{"name": "checkout", "state": "waiting", "tool": "Bash", "detail": "npm run migrate", "activity": "Pediu permissão",
             "notification_type": "permission_prompt", "since": 30}] + rows
    demos = {
        "list3": ("working", rows),
        "list4": ("working", rows + [dict(rows[1], name="api", since=5)]),
        "list1": ("working", rows[:1]),
        "card": ("waiting", card),
        "card1": ("waiting", card[:1]),
        "empty": ("idle", []),
        "done": ("done", [dict(rows[2], name="smart-clock")]),
    }
    for name, (state, sessions) in demos.items():
        data = render_gif(state, sample, sessions=sessions, clock="14:32")
        with open(f"cards/preview_{name}.gif", "wb") as handle:
            handle.write(data)
        print(name, len(data), "bytes", len(frame_plan(state, sample, sessions)), "frames", file=sys.stderr)
