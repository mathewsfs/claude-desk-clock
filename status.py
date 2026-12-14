"""Agrega o estado de várias sessões do Claude Code em um único estado para a tela."""
import json
import os
from dataclasses import dataclass, field

from hook_state import PROC, process_start

WORKING_TTL = 15 * 60   # "working" sem atividade no transcript por mais que isso = sessão morta
DONE_TTL = 10 * 60      # "done" vira "idle" depois disso
WAITING_TTL = 2 * 60 * 60
STALE_TTL = 6 * 60 * 60   # sessão sem nenhum sinal há mais que isso some do placar
ORPHAN_TTL = 24 * 60 * 60 # arquivo sem PID gravado e parado há mais que isso é apagado

PRIORITY = ("waiting", "working", "done", "idle")
ORDER = {state: index for index, state in enumerate(PRIORITY)}


@dataclass
class Summary:
    state: str
    working: int = 0
    waiting: int = 0
    done: int = 0
    total: int = 0
    sessions: list = field(default_factory=list)

    @property
    def key(self):
        """Muda quando o estado geral ou o estado/nome de alguma sessão muda."""
        return (self.state, tuple((s["name"], s["state"]) for s in self.sessions))

    @property
    def tool_key(self):
        return tuple((s.get("tool"), s.get("detail")) for s in self.sessions)

    @property
    def counts(self):
        return {"working": self.working, "waiting": self.waiting, "done": self.done}


def was_interrupted(record):
    """Esc ou permissão negada: o Claude Code não dispara Stop, mas grava a interrupção no transcript."""
    interrupted = record.get("interrupted")
    return bool(interrupted) and record.get("state") in ("working", "waiting") and interrupted >= record.get("ts", 0)


def effective_state(record, now):
    """Estado de uma sessão depois de aplicar os prazos de validade."""
    state = record.get("state", "idle")
    if was_interrupted(record):
        return "idle"
    activity = max(record.get("ts", 0), record.get("activity", 0))
    age = now - activity
    if state == "working" and age > WORKING_TTL:
        return "idle"
    if state == "done" and age > DONE_TTL:
        return "idle"
    if state == "waiting" and age > WAITING_TTL:
        return "idle"
    return state


def session_label(cwd):
    """Nome curto do terminal a partir da pasta: projeto acima de .maestri, senão o nome da pasta."""
    if not cwd:
        return "terminal"
    parts = [p for p in cwd.replace("\\", "/").split("/") if p]
    if ".maestri" in parts:
        index = parts.index(".maestri")
        return parts[index - 1] if index > 0 else "maestri"
    return parts[-1] if parts else "terminal"


def session_name(record):
    """Nome dado com /rename, senão o título automático do Claude Code, senão a pasta."""
    return record.get("title") or session_label(record.get("cwd"))


def short_tool(tool):
    if not tool:
        return None
    if tool.startswith("mcp__"):
        bits = tool.split("__")
        return bits[1] if len(bits) > 1 else tool
    return tool


ACTIVITY_VERB = {
    "Edit": "Editando", "Write": "Editando", "NotebookEdit": "Editando", "MultiEdit": "Editando",
    "Read": "Lendo", "Grep": "Buscando", "Glob": "Buscando",
    "WebFetch": "Pesquisando", "WebSearch": "Pesquisando", "Agent": "Delegando", "Task": "Delegando",
}


def activity_text(session):
    """Frase curta do que o terminal está fazendo, para a lista."""
    state, tool, detail = session.get("state"), session.get("tool_full") or session.get("tool"), session.get("detail")
    if state == "waiting":
        return "Pediu permissão" if session.get("notification_type") == "permission_prompt" else "Esperando você"
    if state == "done":
        return "Pronto"
    if state == "idle":
        return "Interrompido" if session.get("interrupted") else "Livre"
    if not tool:
        return "Pensando"
    if tool.startswith("mcp__"):
        bits = tool.split("__")
        server = bits[1] if len(bits) > 1 else tool
        return f"{server} · {bits[2]}" if len(bits) > 2 else server
    verb = ACTIVITY_VERB.get(tool)
    if verb:
        return f"{verb} {detail}" if detail else verb
    if tool == "Bash":
        return f"Bash · {detail}" if detail else "Bash"
    return f"{tool} · {detail}" if detail else tool


def aggregate(records, now):
    """Estado geral usa os prazos (effective_state); o placar conta cada sessão viva pelo último evento."""
    live = [r for r in records if now - max(r.get("ts", 0), r.get("activity", 0)) <= STALE_TTL]
    summary = Summary(state="idle", total=len(live))
    states = [effective_state(r, now) for r in live]
    summary.working = states.count("working")
    summary.waiting = states.count("waiting")
    summary.done = sum(1 for r, eff in zip(live, states) if r.get("state") == "done" and eff != "working")
    for record, eff in zip(live, states):
        shown = "done" if (eff == "idle" and record.get("state") == "done") else eff
        active = shown in ("working", "waiting")
        started = record.get("turn_started") if shown == "working" else None
        summary.sessions.append({
            "id": record.get("session_id"),
            "name": session_name(record),
            "state": shown,
            "tool": short_tool(record.get("tool")) if active else None,
            "tool_full": record.get("tool") if active else None,
            "detail": record.get("detail") if active else None,
            "prompt": record.get("prompt"),
            "notification_type": record.get("notification_type") if shown == "waiting" else None,
            "since": max(0, now - (started or record.get("ts", now))),
            "interrupted": shown == "idle" and was_interrupted(record),
        })
    for session in summary.sessions:
        session["activity"] = activity_text(session)
    summary.sessions.sort(key=lambda s: (ORDER.get(s["state"], 9), s["name"], str(s["id"])))
    for candidate in PRIORITY:
        if candidate in states:
            summary.state = candidate
            break
    return summary


def load_records(directory, index=None):
    """Lê os arquivos de sessão; usa o mtime do transcript como última atividade.

    Com um TranscriptIndex, também traz o nome da sessão e a última interrupção.
    """
    records = []
    if not os.path.isdir(directory):
        return records
    for name in os.listdir(directory):
        if not name.endswith(".json"):
            continue
        path = os.path.join(directory, name)
        try:
            with open(path, encoding="utf-8") as handle:
                record = json.load(handle)
        except (OSError, ValueError):
            continue
        transcript = record.get("transcript_path")
        if transcript:
            try:
                record["activity"] = os.path.getmtime(transcript)
            except OSError:
                pass
            if index is not None:
                record.update(index.info(transcript))
        records.append(record)
    if index is not None:
        index.forget_except({r.get("transcript_path") for r in records})
    return records


def session_is_dead(record, mtime, now, proc=PROC):
    """O terminal fechou sem o SessionEnd: o processo do Claude não existe mais (ou o PID é de outro processo)."""
    pid = record.get("pid")
    if pid:
        return process_start(pid, proc) != record.get("pid_start")
    return now - mtime > ORPHAN_TTL


def reap_sessions(directory, now, proc=PROC):
    """Apaga os arquivos de sessões cujo terminal já fechou. Devolve os nomes apagados."""
    removed = []
    if not os.path.isdir(directory):
        return removed
    for name in os.listdir(directory):
        if not name.endswith(".json"):
            continue
        path = os.path.join(directory, name)
        try:
            mtime = os.path.getmtime(path)
            with open(path, encoding="utf-8") as handle:
                record = json.load(handle)
        except OSError:
            continue
        except ValueError:
            record = {}
        if not isinstance(record, dict):
            record = {}
        if session_is_dead(record, mtime, now, proc):
            try:
                os.remove(path)
                removed.append(name)
            except OSError:
                pass
    return removed
