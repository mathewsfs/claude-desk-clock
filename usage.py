"""Consumo semanal da conta do Claude.

A fonte principal é a barra de status do Claude Code (~/.claude/statusline.sh), que grava o que recebe em
CACHE_PATH a cada atualização. A API de uso (que limita as consultas) fica só para quando nenhum terminal
atualizou o arquivo há um tempo.
"""
import json
import os
from datetime import datetime
import urllib.error
import urllib.request

CREDENTIALS_PATH = os.path.expanduser("~/.claude/.credentials.json")
USAGE_URL = "https://api.anthropic.com/api/oauth/usage"
CACHE_PATH = os.path.expanduser("~/.local/state/smart-clock/usage.json")
CACHE_MAX_AGE = 24 * 60 * 60


def access_token(path=CREDENTIALS_PATH):
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    return data["claudeAiOauth"]["accessToken"]


def parse_usage(payload):
    """Extrai {five_hour, seven_day} com pct e resets_at do JSON da API."""
    result = {}
    for key in ("five_hour", "seven_day"):
        window = payload.get(key) or {}
        pct = window.get("utilization")
        result[key] = {
            "pct": None if pct is None else int(round(pct)),
            "resets_at": window.get("resets_at"),
        }
    return result


def fetch_usage(timeout=15):
    req = urllib.request.Request(
        USAGE_URL,
        headers={
            "Authorization": f"Bearer {access_token()}",
            "anthropic-beta": "oauth-2025-04-20",
            "User-Agent": "smart-clock-status/1.0",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return parse_usage(json.load(resp))


def parse_reset(value):
    """resets_at em segundos desde 1970: a API manda texto ISO, a barra de status manda número."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
    except ValueError:
        try:
            return float(value)
        except ValueError:
            return None


def merge(old, new):
    """Junta um consumo novo ao atual. Na mesma semana o uso só cresce: um terminal parado que redesenha a barra
    com um número antigo não pode baixar a porcentagem."""
    if not old:
        return new
    old_week, new_week = old.get("seven_day") or {}, (new or {}).get("seven_day") or {}
    old_reset, new_reset = parse_reset(old_week.get("resets_at")), parse_reset(new_week.get("resets_at"))
    same_week = old_reset is not None and new_reset is not None and abs(old_reset - new_reset) < 3600
    if same_week and (old_week.get("pct") or 0) > (new_week.get("pct") or 0):
        return old
    return new


def save_cache(data, fetched_at, path=CACHE_PATH):
    """Guarda o último consumo bom para um reinício do serviço não apagar a barra."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump({"fetched_at": fetched_at, "usage": data}, handle)
    os.replace(tmp, path)


def load_cache(now, path=CACHE_PATH):
    """(consumo, quando foi buscado) do cache, ou (None, 0.0) se não houver ou for velho demais."""
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
        fetched_at = float(data["fetched_at"])
        if now - fetched_at <= CACHE_MAX_AGE and isinstance(data.get("usage"), dict):
            return data["usage"], fetched_at
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None, 0.0


if __name__ == "__main__":
    print(json.dumps(fetch_usage(), indent=2))
