#!/usr/bin/env python3
"""Daemon: observa as sessões do Claude Code e o consumo da conta e mantém o GIF de status na tela do relógio."""
import logging
import os
import subprocess
import sys
import time

import clock_api
import render
import status
import transcript
import usage

POLL_SECONDS = 1
USAGE_STALE = 30 * 60      # a barra de status dos terminais atualiza o consumo; a API só entra se ninguém atualizou há 30 min
USAGE_RETRY = 10 * 60      # depois de uma falha na API, espera 10 min e dobra até USAGE_MAX_BACKOFF
USAGE_MAX_BACKOFF = 60 * 60
MIN_UPLOAD_GAP = 5         # proteção da flash: no máximo um upload a cada 5 s
TOOL_REFRESH_GAP = 20      # se só a ferramenta em uso mudou, atualiza no máximo a cada 20 s
CARD_TTL = 180             # validade do cartão no relógio: se o PC sumir, ele sai sozinho
KEEP_EVERY = 60            # renova a validade sem reenviar o GIF
CLOCK_AFTER_IDLE = 30 * 60 # sem nenhum terminal trabalhando ou esperando por isso, o cartão sai e fica a rotação do relógio
SOUND_ENABLED = os.environ.get("SMART_CLOCK_SOUND", "1") != "0"
SOUND_DIR = "/usr/share/sounds/freedesktop/stereo"
SOUNDS = {"waiting": "message-new-instant.oga", "done": "complete.oga"}
SOUND_GAP = 2
OFFLINE_ALERT_AFTER = 10 * 60  # relógio sem responder por isso vira notificação no PC
MODE_EVERY = 30                # lê no /status o modo da tela escolhido no relógio
PROBE_EVERY = 2 * 60           # sem envio nenhum (modo relógio, nada mudando), testa se ele responde
REAP_EVERY = 60                # procura arquivos de sessões cujo terminal já fechou
STATE_DIR = os.environ.get("SMART_CLOCK_STATE_DIR", os.path.expanduser("~/.local/state/smart-clock/sessions"))

log = logging.getLogger("smart-clock")


def card_wanted(mode, waiting, idle_s):
    """Vale a pena ter o cartão no relógio? Modos: 0 só relógio, 1 só GIF, 2 só Claude, 3 e 4 Claude quando chamar.

    Nos modos 0 e 1 o relógio não mostraria; nos 3 e 4 só mostra urgente. Sem modo conhecido (relógio antigo ou
    sem resposta), vale a regra antiga: o cartão sai depois de CLOCK_AFTER_IDLE sem atividade.
    """
    if mode == 2:
        return True
    if mode in (0, 1):
        return False
    if mode in (3, 4):
        return waiting > 0
    return idle_s < CLOCK_AFTER_IDLE


class Pusher:
    """Mantém o cartão do Claude no relógio: envia o GIF com validade e renova sem reenviar."""

    def __init__(self, api=clock_api):
        self.api = api
        self.last_upload = 0.0
        self.last_keep = 0.0
        self.last_key = None
        self.last_tool_key = None
        self.showing = False

    def push(self, data, now, urgent=False):
        self.api.card_put(data, CARD_TTL, urgent=urgent)
        self.last_upload = self.last_keep = now
        self.showing = True

    def keep_alive(self, now):
        """Renova a validade a cada KEEP_EVERY. Se o cartão já venceu (404), força reenviar."""
        if not self.showing or now - self.last_keep < KEEP_EVERY:
            return False
        self.last_keep = now
        try:
            self.api.card_keep(CARD_TTL)
        except self.api.ClockError as exc:
            if exc.code != 404:
                raise
            self.showing = False
            self.last_key = None
            return False
        return True

    def clear(self):
        self.api.card_clear()
        self.showing = False


class Sounds:
    """Toca um som no PC quando um terminal passa a precisar de você ou termina o que estava fazendo."""

    def __init__(self, enabled=SOUND_ENABLED):
        self.enabled = enabled
        self.previous = None
        self.last_played = 0.0
        self.children = []

    def pick(self, sessions):
        current = {s["id"]: s["state"] for s in sessions}
        previous, self.previous = self.previous, current
        if previous is None:
            return None
        if any(state == "waiting" and previous.get(sid) != "waiting" for sid, state in current.items()):
            return "waiting"
        if any(state == "done" and previous.get(sid) in ("working", "waiting") for sid, state in current.items()):
            return "done"
        return None

    def update(self, sessions, now):
        self.children = [child for child in self.children if child.poll() is None]
        event = self.pick(sessions)
        if not event or not self.enabled or now - self.last_played < SOUND_GAP:
            return
        self.last_played = now
        try:
            self.children.append(subprocess.Popen(
                ["pw-play", os.path.join(SOUND_DIR, SOUNDS[event])],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            ))
        except OSError as exc:
            log.warning("não consegui tocar o som: %s", exc)


def notify(title, body):
    try:
        subprocess.run(["notify-send", "-a", "Smart Clock", "-i", "clock", title, body],
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
    except (OSError, subprocess.SubprocessError) as exc:
        log.warning("não consegui mostrar a notificação: %s", exc)


class ClockWatch:
    """Avisa no PC quando o relógio passa OFFLINE_ALERT_AFTER sem responder, e de novo quando ele volta."""

    def __init__(self, now, alert=notify):
        self.alert = alert
        self.last_contact = now
        self.first_fail = None
        self.alerted = False

    def ok(self, now):
        self.last_contact = now
        self.first_fail = None
        if self.alerted:
            self.alerted = False
            log.info("relógio respondeu de novo")
            self.alert("Relógio de volta", "A tela do Claude voltou a ser atualizada.")

    def fail(self, now):
        self.last_contact = now
        if self.first_fail is None:
            self.first_fail = now
        if not self.alerted and now - self.first_fail >= OFFLINE_ALERT_AFTER:
            self.alerted = True
            minutes = int(now - self.first_fail) // 60
            log.warning("relógio sem responder há %d min", minutes)
            self.alert("Relógio fora do ar",
                       f"Sem resposta de {clock_api.CLOCK_HOST} há {minutes} min. "
                       "Se não voltar sozinho, desligue e ligue o relógio da tomada.")

    def probe_due(self, now):
        return now - self.last_contact >= PROBE_EVERY


class UsageSource:
    """Consumo semanal: lê o que a barra de status gravou e só consulta a API quando o dado está velho."""

    def __init__(self, now, fetch=usage.fetch_usage, load=usage.load_cache, save=usage.save_cache):
        self.fetch, self.load, self.save = fetch, load, save
        self.current, self.updated_at = load(now)
        self.retry_wait = USAGE_RETRY
        self.next_api_at = 0.0

    def update(self, now):
        cached, cached_at = self.load(now)
        if cached is not None and cached_at > self.updated_at:
            self.current = usage.merge(self.current, cached)
            self.updated_at = cached_at
        if now - self.updated_at < USAGE_STALE or now < self.next_api_at:
            return self.current
        try:
            self.current = self.fetch()
            self.updated_at = now
            self.save(self.current, now)
            self.retry_wait = USAGE_RETRY
            log.info("consumo semanal pela API: %s%%", self.current["seven_day"]["pct"])
        except Exception as exc:
            self.next_api_at = now + self.retry_wait
            log.warning("falha ao consultar consumo (próxima em %d min): %s", self.retry_wait // 60, exc)
            self.retry_wait = min(self.retry_wait * 2, USAGE_MAX_BACKOFF)
        return self.current


def run():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", stream=sys.stderr)
    if not clock_api.CLOCK_HOST:
        sys.exit("defina CLOCK_HOST com o IP do relógio (Environment=CLOCK_HOST=... no serviço)")
    pusher = Pusher()
    sounds = Sounds()
    index = transcript.TranscriptIndex()
    usage_source = UsageSource(time.time())
    watch = ClockWatch(time.time())
    last_reap = 0.0
    last_active = time.time()
    clock_mode = False        # sem cartão: o relógio mostra o que o modo dele manda (relógio ou GIFs)
    last_clear_try = 0.0
    screen_mode = None        # modo da tela lido do relógio (None até a primeira leitura)
    last_mode_read = 0.0
    while True:
        now = time.time()
        if now - last_reap >= REAP_EVERY:
            last_reap = now
            removed = status.reap_sessions(STATE_DIR, now)
            if removed:
                log.info("apagados %d arquivos de sessões já fechadas", len(removed))
        summary = status.aggregate(status.load_records(STATE_DIR, index), now)
        sounds.update(summary.sessions, now)
        if summary.state in ("working", "waiting"):
            last_active = now
        if now - last_mode_read >= MODE_EVERY:
            last_mode_read = now
            try:
                screen_mode = clock_api.status().get("mode")
                watch.ok(now)
            except Exception as exc:
                watch.fail(now)
                log.warning("não consegui ler o modo da tela: %s", exc)
        want_clock = not card_wanted(screen_mode, summary.waiting, now - last_active)
        if want_clock and not clock_mode and now - last_clear_try >= MIN_UPLOAD_GAP:
            last_clear_try = now
            try:
                pusher.clear()
                watch.ok(now)
                clock_mode = True
                log.info("cartão sai (modo da tela %s, %d esperando, %d min sem atividade)", screen_mode, summary.waiting, (now - last_active) // 60)
            except Exception as exc:
                watch.fail(now)
                log.warning("falha ao tirar o cartão: %s", exc)
        if clock_mode and not want_clock:
            clock_mode = False
            pusher.last_key = None  # força reenviar o cartão
            log.info("atividade nova: cartão do Claude de volta")
        current_usage = usage_source.update(now)
        clock = time.strftime("%H:%M", time.localtime(now))
        week = (current_usage or {}).get("seven_day", {}).get("pct")
        key = (summary.key, render.visual_state(summary.state, current_usage), clock, week)
        since_upload = now - pusher.last_upload
        state_changed = key != pusher.last_key and since_upload >= MIN_UPLOAD_GAP
        tool_changed = summary.tool_key != pusher.last_tool_key and since_upload >= TOOL_REFRESH_GAP
        if not want_clock and (state_changed or tool_changed):
            data = render.render_gif(summary.state, current_usage, sessions=summary.sessions, clock=clock)
            try:
                pusher.push(data, now, urgent=summary.waiting > 0)
                watch.ok(now)
                pusher.last_key = key
                pusher.last_tool_key = summary.tool_key
                log.info("tela: %s (%d trabalhando, %d prontas, %d esperando, %d bytes)", summary.state, summary.working, summary.done, summary.waiting, len(data))
            except Exception as exc:
                watch.fail(now)
                log.warning("falha ao enviar para o relógio: %s", exc)
                pusher.last_upload = now
        elif not want_clock:
            try:
                if pusher.keep_alive(now):
                    watch.ok(now)
            except Exception as exc:
                watch.fail(now)
                log.warning("falha ao renovar o cartão: %s", exc)
        if watch.probe_due(now):
            try:
                clock_api.status()
                watch.ok(now)
            except Exception as exc:
                watch.fail(now)
                log.warning("relógio não respondeu ao teste: %s", exc)
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    try:
        run()
    except KeyboardInterrupt:
        pass
