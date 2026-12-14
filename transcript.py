"""Lê, de forma incremental, o transcript de cada sessão: nome da sessão e última interrupção.

O transcript pode ter vários MB, então só o trecho novo desde a última leitura é processado,
e só as linhas que contêm um dos marcadores passam pelo parser de JSON.
"""
import json
import os
from datetime import datetime

CUSTOM_TITLE = b'"custom-title"'
AI_TITLE = b'"ai-title"'
INTERRUPT = b"[Request interrupted by user"


def parse_timestamp(value):
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    except (AttributeError, ValueError):
        return None


def is_interrupt(entry):
    """Linha que o Claude Code grava quando você aperta Esc ou nega uma permissão."""
    if entry.get("type") != "user" or entry.get("isSidechain"):
        return False
    content = (entry.get("message") or {}).get("content")
    if isinstance(content, str):
        return content.startswith("[Request interrupted by user")
    if isinstance(content, list):
        return any(
            isinstance(item, dict) and item.get("type") == "text"
            and str(item.get("text", "")).startswith("[Request interrupted by user")
            for item in content
        )
    return False


def scan_lines(entry, chunk):
    for line in chunk.split(b"\n"):
        if CUSTOM_TITLE in line or AI_TITLE in line or INTERRUPT in line:
            try:
                data = json.loads(line)
            except ValueError:
                continue
            if not isinstance(data, dict):
                continue
            kind = data.get("type")
            if kind == "custom-title" and data.get("customTitle"):
                entry["custom_title"] = str(data["customTitle"]).strip() or None
            elif kind == "ai-title" and data.get("aiTitle"):
                entry["ai_title"] = str(data["aiTitle"]).strip() or None
            elif is_interrupt(data):
                entry["interrupted"] = parse_timestamp(data.get("timestamp")) or entry.get("interrupted")


class TranscriptIndex:
    def __init__(self):
        self._entries = {}

    def info(self, path):
        """{'title': nome da sessão ou None, 'interrupted': epoch da última interrupção ou None}."""
        try:
            size = os.path.getsize(path)
        except OSError:
            return {"title": None, "interrupted": None}
        entry = self._entries.get(path)
        if entry is None or size < entry["offset"]:
            entry = {"offset": 0, "custom_title": None, "ai_title": None, "interrupted": None}
            self._entries[path] = entry
        if size > entry["offset"]:
            with open(path, "rb") as handle:
                handle.seek(entry["offset"])
                data = handle.read(size - entry["offset"])
            end = data.rfind(b"\n")
            if end >= 0:
                scan_lines(entry, data[:end])
                entry["offset"] += end + 1
        return {"title": entry["custom_title"] or entry["ai_title"], "interrupted": entry["interrupted"]}

    def forget_except(self, paths):
        for path in list(self._entries):
            if path not in paths:
                del self._entries[path]
