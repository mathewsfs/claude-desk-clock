#!/usr/bin/env python3
"""Hook do Claude Code: grava o estado da sessão atual em um arquivo por sessão.

Uso (configurado em ~/.claude/settings.json): python3 -I hook_state.py <EVENTO>
Recebe o JSON do hook em stdin. Nunca falha: qualquer erro sai com código 0.
"""
import json
import os
import sys
import time

DEFAULT_STATE_DIR = os.path.expanduser("~/.local/state/smart-clock/sessions")
MAX_TEXT = 80

EVENT_STATE = {
    "SessionStart": "idle",
    "UserPromptSubmit": "working",
    "PreToolUse": "working",
    "PostToolUse": "working",
    "PostToolUseFailure": "working",
    "PermissionRequest": "waiting",
    "Stop": "done",
    "Notification": "waiting",
}
CARRY_FIELDS = ("tool", "detail", "prompt", "turn_started", "notification_type")
PROC = "/proc"
MAX_ANCESTORS = 6


def process_start(pid, proc=PROC):
    """Instante de início do processo (campo 22 do /proc/<pid>/stat): separa um PID reaproveitado do original."""
    try:
        with open(os.path.join(proc, str(pid), "stat"), encoding="utf-8") as handle:
            fields = handle.read().rsplit(")", 1)[1].split()
        return int(fields[19])
    except (OSError, IndexError, ValueError):
        return None


def claude_process(proc=PROC):
    """(pid, início) do processo do Claude Code que chamou o hook, subindo pelos pais; (None, None) se não achar."""
    pid = os.getppid()
    for _ in range(MAX_ANCESTORS):
        if pid <= 1:
            break
        try:
            with open(os.path.join(proc, str(pid), "comm"), encoding="utf-8") as handle:
                name = handle.read().strip()
            with open(os.path.join(proc, str(pid), "stat"), encoding="utf-8") as handle:
                parent = int(handle.read().rsplit(")", 1)[1].split()[1])
        except (OSError, IndexError, ValueError):
            break
        if name.startswith("claude"):
            return pid, process_start(pid, proc)
        pid = parent
    return None, None


def state_dir():
    return os.environ.get("SMART_CLOCK_STATE_DIR", DEFAULT_STATE_DIR)


def valid_session_id(value):
    return bool(value) and all(c.isalnum() or c in "-_" for c in value)


def one_line(text):
    if not isinstance(text, str):
        return None
    text = " ".join(text.split())
    return text[:MAX_TEXT] if text else None


def tool_detail(tool, tool_input):
    """Resumo curto da entrada da ferramenta: comando do Bash, nome do arquivo, padrão de busca…"""
    if not isinstance(tool_input, dict):
        return None
    if tool == "Bash":
        return one_line(tool_input.get("description") or tool_input.get("command"))
    for key in ("file_path", "notebook_path", "path"):
        value = tool_input.get(key)
        if isinstance(value, str) and value:
            return os.path.basename(value.rstrip("/")) or value
    for key in ("pattern", "query", "url", "skill", "description", "prompt"):
        value = one_line(tool_input.get(key))
        if value:
            return value
    return None


def record_for(event, payload, previous, now):
    state = EVENT_STATE.get(event)
    if event == "Notification" and payload.get("notification_type") == "idle_prompt":
        state = "done"
    if not state:
        return None
    record = {key: (previous or {}).get(key) for key in CARRY_FIELDS}
    record.update({
        "session_id": payload.get("session_id"),
        "state": state,
        "event": event,
        "ts": now,
        "cwd": payload.get("cwd") or (previous or {}).get("cwd"),
        "transcript_path": payload.get("transcript_path") or (previous or {}).get("transcript_path"),
        "pid": (previous or {}).get("pid"),
        "pid_start": (previous or {}).get("pid_start"),
    })
    if event == "SessionStart":
        for key in CARRY_FIELDS:
            record[key] = None
    elif event == "UserPromptSubmit":
        record.update(prompt=one_line(payload.get("prompt")), tool=None, detail=None, turn_started=now, notification_type=None)
    elif event in ("PreToolUse", "PostToolUse", "PostToolUseFailure"):
        tool = payload.get("tool_name")
        if tool:
            record.update(tool=tool, detail=tool_detail(tool, payload.get("tool_input")))
        record["notification_type"] = None
        record["turn_started"] = record.get("turn_started") or now
    elif event == "PermissionRequest":
        tool = payload.get("tool_name")
        if tool:
            record.update(tool=tool, detail=tool_detail(tool, payload.get("tool_input")))
        record["notification_type"] = "permission_prompt"
    elif event == "Stop":
        record.update(tool=None, detail=None, turn_started=None, notification_type=None)
    elif event == "Notification":
        record["notification_type"] = payload.get("notification_type")
        if state == "done":
            record.update(tool=None, detail=None, turn_started=None)
    return record


def load_previous(path):
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def handle(event, payload, now=None, process=None):
    session_id = str(payload.get("session_id") or "")
    if not valid_session_id(session_id):
        return
    path = os.path.join(state_dir(), session_id + ".json")
    if event == "SessionEnd":
        try:
            os.remove(path)
        except FileNotFoundError:
            pass
        return
    record = record_for(event, payload, load_previous(path), now or time.time())
    if record is None:
        return
    pid, started = process if process is not None else claude_process()
    if pid:
        record.update(pid=pid, pid_start=started)
    os.makedirs(state_dir(), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle_:
        json.dump(record, handle_)
    os.replace(tmp, path)


def main(argv):
    try:
        payload = json.load(sys.stdin)
    except Exception:
        payload = {}
    if not isinstance(payload, dict):
        payload = {}
    event = argv[0] if argv else str(payload.get("hook_event_name") or "")
    try:
        handle(event, payload)
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
