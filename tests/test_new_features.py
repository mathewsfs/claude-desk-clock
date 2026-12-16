import json
import os
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import claude_status_daemon as daemon  # noqa: E402
import hook_state  # noqa: E402
import status  # noqa: E402
import transcript  # noqa: E402

NOW = 1_800_000_000.0


def line(**data):
    return json.dumps(data) + "\n"


class PermissionHookTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["SMART_CLOCK_STATE_DIR"] = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()
        os.environ.pop("SMART_CLOCK_STATE_DIR", None)

    def read(self, sid):
        with open(os.path.join(self.tmp.name, sid + ".json"), encoding="utf-8") as handle:
            return json.load(handle)

    def test_permission_request_is_waiting_with_tool(self):
        hook_state.handle("UserPromptSubmit", {"session_id": "p", "cwd": "/x"})
        hook_state.handle("PermissionRequest", {"session_id": "p", "tool_name": "Bash", "tool_input": {"command": "npm run migrate"}})
        record = self.read("p")
        self.assertEqual(record["state"], "waiting")
        self.assertEqual(record["notification_type"], "permission_prompt")
        self.assertEqual(record["detail"], "npm run migrate")

    def test_tool_result_after_approval_goes_back_to_working(self):
        hook_state.handle("PermissionRequest", {"session_id": "p", "tool_name": "Bash", "tool_input": {"command": "ls"}})
        hook_state.handle("PostToolUse", {"session_id": "p", "tool_name": "Bash", "tool_input": {"command": "ls"}})
        self.assertEqual(self.read("p")["state"], "working")
        hook_state.handle("PermissionRequest", {"session_id": "p", "tool_name": "Bash", "tool_input": {"command": "x"}})
        hook_state.handle("PostToolUseFailure", {"session_id": "p", "tool_name": "Bash", "tool_input": {"command": "x"}})
        self.assertEqual(self.read("p")["state"], "working")


class TranscriptTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "t.jsonl")

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, text, mode="a"):
        with open(self.path, mode, encoding="utf-8") as handle:
            handle.write(text)

    def test_custom_title_wins_over_ai_title(self):
        self.write(line(type="ai-title", aiTitle="Título automático"), "w")
        index = transcript.TranscriptIndex()
        self.assertEqual(index.info(self.path)["title"], "Título automático")
        self.write(line(type="custom-title", customTitle="meu-nome"))
        self.write(line(type="ai-title", aiTitle="Outro automático"))
        self.assertEqual(index.info(self.path)["title"], "meu-nome")

    def test_interrupt_detected_but_not_inside_tool_results(self):
        tool_result = {"role": "user", "content": [{"type": "tool_result", "content": "[Request interrupted by user] no grep"}]}
        self.write(line(type="user", message=tool_result, timestamp="2026-11-04T12:00:00Z"), "w")
        index = transcript.TranscriptIndex()
        self.assertIsNone(index.info(self.path)["interrupted"])
        interrupt = {"role": "user", "content": [{"type": "text", "text": "[Request interrupted by user for tool use]"}]}
        self.write(line(type="user", message=interrupt, timestamp="2026-11-04T12:00:05Z"))
        self.assertAlmostEqual(index.info(self.path)["interrupted"], 1793793605.0)

    def test_partial_last_line_is_read_later(self):
        full = line(type="custom-title", customTitle="depois")
        self.write(full[:10], "w")
        index = transcript.TranscriptIndex()
        self.assertIsNone(index.info(self.path)["title"])
        self.write(full[10:])
        self.assertEqual(index.info(self.path)["title"], "depois")

    def test_missing_file(self):
        self.assertEqual(transcript.TranscriptIndex().info(self.path + "x"), {"title": None, "interrupted": None})


class InterruptAndNameTests(unittest.TestCase):
    def test_interrupt_after_last_event_turns_idle(self):
        record = {"state": "waiting", "ts": NOW - 30, "interrupted": NOW - 10, "cwd": "/p", "session_id": "1"}
        summary = status.aggregate([record], NOW)
        self.assertEqual(summary.state, "idle")
        self.assertEqual(summary.sessions[0]["activity"], "Interrompido")

    def test_new_prompt_after_interrupt_is_working_again(self):
        record = {"state": "working", "ts": NOW - 5, "interrupted": NOW - 60, "cwd": "/p"}
        self.assertEqual(status.aggregate([record], NOW).state, "working")

    def test_session_name_prefers_title(self):
        self.assertEqual(status.session_name({"title": "Claude-mini-screen", "cwd": "/x/smart-clock"}), "Claude-mini-screen")
        self.assertEqual(status.session_name({"cwd": "/x/smart-clock"}), "smart-clock")


class NameFitTests(unittest.TestCase):
    def test_compact_name_drops_connectors(self):
        import render
        self.assertEqual(render.compact_name("Instalação do servidor Jellyfin"), "Instalação servidor Jellyfin")
        self.assertEqual(render.compact_name("A casa"), "A casa")

    def test_fit_name_never_exceeds_width(self):
        import render
        from PIL import Image, ImageDraw
        draw = ImageDraw.Draw(Image.new("RGB", (10, 10)))
        for name in ("curto", "Conexão com o servidor de homologação", "x" * 80):
            text, fnt = render.fit_name(draw, name, (20, 18, 17), 150)
            self.assertLessEqual(draw.textlength(text, font=fnt), 150)
        self.assertEqual(render.fit_name(draw, "curto", (20, 18), 150)[0], "curto")


class UsageCacheTests(unittest.TestCase):
    def test_cache_round_trip_and_expiry(self):
        import usage
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "sub", "usage.json")
            self.assertEqual(usage.load_cache(NOW, path), (None, 0.0))
            data = {"seven_day": {"pct": 14, "resets_at": None}}
            usage.save_cache(data, NOW, path)
            self.assertEqual(usage.load_cache(NOW + 60, path), (data, NOW))
            self.assertEqual(usage.load_cache(NOW + usage.CACHE_MAX_AGE + 1, path), (None, 0.0))


class SoundTests(unittest.TestCase):
    def test_sound_on_transitions_only(self):
        sounds = daemon.Sounds(enabled=False)
        self.assertIsNone(sounds.pick([{"id": "a", "state": "working"}]))
        self.assertEqual(sounds.pick([{"id": "a", "state": "waiting"}]), "waiting")
        self.assertIsNone(sounds.pick([{"id": "a", "state": "waiting"}]))
        self.assertIsNone(sounds.pick([{"id": "a", "state": "working"}]))
        self.assertEqual(sounds.pick([{"id": "a", "state": "done"}]), "done")
        self.assertIsNone(sounds.pick([{"id": "a", "state": "idle"}]))

    def test_waiting_beats_done_in_same_tick(self):
        sounds = daemon.Sounds(enabled=False)
        sounds.pick([{"id": "a", "state": "working"}, {"id": "b", "state": "working"}])
        self.assertEqual(sounds.pick([{"id": "a", "state": "done"}, {"id": "b", "state": "waiting"}]), "waiting")


if __name__ == "__main__":
    unittest.main()


def fake_proc(root, pid, comm, ppid, start):
    os.makedirs(os.path.join(root, str(pid)), exist_ok=True)
    with open(os.path.join(root, str(pid), "comm"), "w", encoding="utf-8") as handle:
        handle.write(comm + "\n")
    fields = ["S", str(ppid)] + ["0"] * 17 + [str(start)] + ["0"] * 5
    with open(os.path.join(root, str(pid), "stat"), "w", encoding="utf-8") as handle:
        handle.write(f"{pid} ({comm}) " + " ".join(fields) + "\n")


class ProcessTrackingTests(unittest.TestCase):
    def setUp(self):
        self.proc = tempfile.TemporaryDirectory()
        self.sessions = tempfile.TemporaryDirectory()
        os.environ["SMART_CLOCK_STATE_DIR"] = self.sessions.name

    def tearDown(self):
        self.proc.cleanup()
        self.sessions.cleanup()
        os.environ.pop("SMART_CLOCK_STATE_DIR", None)

    def write_session(self, sid, record, age=0):
        path = os.path.join(self.sessions.name, sid + ".json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(record, handle)
        os.utime(path, (NOW - age, NOW - age))
        return path

    def test_process_start_reads_field_22_even_with_spaces_in_name(self):
        fake_proc(self.proc.name, 50, "claude (x) y", 1, 12345)
        self.assertEqual(hook_state.process_start(50, self.proc.name), 12345)
        self.assertIsNone(hook_state.process_start(51, self.proc.name))

    def test_claude_process_walks_up_parents(self):
        ppid = os.getppid()
        fake_proc(self.proc.name, ppid, "sh", 700, 1)
        fake_proc(self.proc.name, 700, "claude", 2, 999)
        self.assertEqual(hook_state.claude_process(self.proc.name), (700, 999))

    def test_claude_process_not_found(self):
        fake_proc(self.proc.name, os.getppid(), "bash", 1, 1)
        self.assertEqual(hook_state.claude_process(self.proc.name), (None, None))

    def test_hook_records_pid_and_keeps_it_when_lookup_fails(self):
        hook_state.handle("SessionStart", {"session_id": "s", "cwd": "/x"}, process=(700, 999))
        hook_state.handle("Stop", {"session_id": "s"}, process=(None, None))
        with open(os.path.join(self.sessions.name, "s.json"), encoding="utf-8") as handle:
            record = json.load(handle)
        self.assertEqual((record["pid"], record["pid_start"]), (700, 999))

    def test_reap_removes_only_dead_sessions(self):
        fake_proc(self.proc.name, 700, "claude", 1, 999)
        alive = self.write_session("alive", {"pid": 700, "pid_start": 999})
        self.write_session("gone", {"pid": 701, "pid_start": 5})
        self.write_session("reused", {"pid": 700, "pid_start": 111})
        recent = self.write_session("old-format", {"state": "done"}, age=60)
        self.write_session("orphan", {"state": "done"}, age=status.ORPHAN_TTL + 60)
        removed = status.reap_sessions(self.sessions.name, NOW, self.proc.name)
        self.assertEqual(sorted(removed), ["gone.json", "orphan.json", "reused.json"])
        self.assertTrue(os.path.exists(alive) and os.path.exists(recent))


class UsageSourceTests(unittest.TestCase):
    def make(self, cache, fetch=None):
        self.cache = cache
        self.saved = []
        self.fetches = 0

        def fetch_():
            self.fetches += 1
            return fetch() if callable(fetch) else fetch

        return daemon.UsageSource(NOW, fetch=fetch_, load=lambda now: self.cache, save=lambda d, t: self.saved.append((d, t)))

    def test_fresh_statusline_data_skips_api(self):
        week = {"seven_day": {"pct": 6, "resets_at": NOW + 3600 * 50}}
        source = self.make((week, NOW - 60))
        self.assertEqual(source.update(NOW), week)
        self.assertEqual(self.fetches, 0)

    def test_stale_data_uses_api_and_backs_off(self):
        def boom():
            raise OSError("429")
        source = self.make((None, 0.0), fetch=boom)
        source.update(NOW)
        source.update(NOW + 60)
        self.assertEqual(self.fetches, 1)
        source.update(NOW + daemon.USAGE_RETRY)
        self.assertEqual(self.fetches, 2)
        source.update(NOW + daemon.USAGE_RETRY + daemon.USAGE_RETRY)
        self.assertEqual(self.fetches, 2)

    def test_newer_statusline_value_replaces_current(self):
        reset = NOW + 3600 * 50
        source = self.make(({"seven_day": {"pct": 6, "resets_at": reset}}, NOW - 60))
        source.update(NOW)
        self.cache = ({"seven_day": {"pct": 8, "resets_at": reset}}, NOW + 5)
        self.assertEqual(source.update(NOW + 10)["seven_day"]["pct"], 8)

    def test_merge_never_lowers_same_week(self):
        old = {"seven_day": {"pct": 9, "resets_at": "2026-11-14T13:00:00.24+00:00"}}
        lower = {"seven_day": {"pct": 7, "resets_at": 1794661200}}
        new_week = {"seven_day": {"pct": 1, "resets_at": 1794661200 + 7 * 86400}}
        self.assertIs(daemon.usage.merge(old, lower), old)
        self.assertIs(daemon.usage.merge(old, new_week), new_week)

    def test_parse_reset_accepts_iso_and_epoch(self):
        self.assertEqual(daemon.usage.parse_reset("2026-11-14T13:00:00+00:00"), 1794661200.0)
        self.assertEqual(daemon.usage.parse_reset(1794661200), 1794661200.0)
        self.assertIsNone(daemon.usage.parse_reset(None))
        self.assertIsNone(daemon.usage.parse_reset("amanhã"))


class ResetLabelTests(unittest.TestCase):
    def test_labels(self):
        import render
        now = time.mktime((2026, 11, 10, 18, 0, 0, 0, 0, -1))
        saturday = time.mktime((2026, 11, 14, 10, 0, 0, 0, 0, -1))
        self.assertEqual(render.reset_label(saturday, now), "zera sáb")
        self.assertEqual(render.reset_label(saturday, saturday - 3600 * 5), "zera 10h")
        self.assertEqual(render.reset_label(saturday + 1800, saturday - 3600), "zera 10h30")
        self.assertEqual(render.reset_label(None, now), "semana")
        self.assertEqual(render.reset_label(now - 10, now), "semana")


class ClockWatchTests(unittest.TestCase):
    def test_alerts_once_after_ten_minutes_and_when_back(self):
        alerts = []
        watch = daemon.ClockWatch(NOW, alert=lambda title, body: alerts.append(title))
        watch.fail(NOW)
        watch.fail(NOW + daemon.OFFLINE_ALERT_AFTER - 1)
        self.assertEqual(alerts, [])
        watch.fail(NOW + daemon.OFFLINE_ALERT_AFTER)
        watch.fail(NOW + daemon.OFFLINE_ALERT_AFTER + 60)
        self.assertEqual(alerts, ["Relógio fora do ar"])
        watch.ok(NOW + daemon.OFFLINE_ALERT_AFTER + 120)
        watch.ok(NOW + daemon.OFFLINE_ALERT_AFTER + 180)
        self.assertEqual(alerts, ["Relógio fora do ar", "Relógio de volta"])

    def test_short_outage_is_silent_and_probe_timing(self):
        alerts = []
        watch = daemon.ClockWatch(NOW, alert=lambda title, body: alerts.append(title))
        watch.fail(NOW)
        watch.ok(NOW + 60)
        self.assertEqual(alerts, [])
        self.assertFalse(watch.probe_due(NOW + 60 + daemon.PROBE_EVERY - 1))
        self.assertTrue(watch.probe_due(NOW + 60 + daemon.PROBE_EVERY))
