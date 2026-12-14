import io
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import hook_state  # noqa: E402
import render  # noqa: E402
import usage  # noqa: E402
from PIL import Image  # noqa: E402


class HookTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["SMART_CLOCK_STATE_DIR"] = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()
        os.environ.pop("SMART_CLOCK_STATE_DIR", None)

    def read(self, sid):
        with open(os.path.join(self.tmp.name, sid + ".json"), encoding="utf-8") as handle:
            return json.load(handle)

    def test_prompt_marks_working_and_stop_marks_done(self):
        hook_state.handle("UserPromptSubmit", {"session_id": "abc-1", "cwd": "/x"})
        self.assertEqual(self.read("abc-1")["state"], "working")
        hook_state.handle("Stop", {"session_id": "abc-1"})
        self.assertEqual(self.read("abc-1")["state"], "done")

    def test_idle_prompt_notification_is_done_not_waiting(self):
        hook_state.handle("Notification", {"session_id": "s", "notification_type": "permission_prompt"})
        self.assertEqual(self.read("s")["state"], "waiting")
        hook_state.handle("Notification", {"session_id": "s", "notification_type": "idle_prompt"})
        self.assertEqual(self.read("s")["state"], "done")

    def test_tool_and_prompt_carry_over_until_stop(self):
        hook_state.handle("UserPromptSubmit", {"session_id": "t", "prompt": "roda  a\nmigração", "cwd": "/p"})
        hook_state.handle("PreToolUse", {"session_id": "t", "tool_name": "Bash", "tool_input": {"command": "npm run migrate"}})
        hook_state.handle("Notification", {"session_id": "t", "notification_type": "permission_prompt"})
        record = self.read("t")
        self.assertEqual(record["state"], "waiting")
        self.assertEqual((record["tool"], record["detail"], record["prompt"]), ("Bash", "npm run migrate", "roda a migração"))
        self.assertEqual(record["cwd"], "/p")
        self.assertIsNotNone(record["turn_started"])
        hook_state.handle("Stop", {"session_id": "t"})
        record = self.read("t")
        self.assertIsNone(record["tool"])
        self.assertEqual(record["prompt"], "roda a migração")

    def test_tool_detail_variants(self):
        self.assertEqual(hook_state.tool_detail("Edit", {"file_path": "/a/b/Hero.tsx"}), "Hero.tsx")
        self.assertEqual(hook_state.tool_detail("Grep", {"pattern": "TODO"}), "TODO")
        self.assertEqual(hook_state.tool_detail("Bash", {"command": "ls", "description": "Listar arquivos"}), "Listar arquivos")
        self.assertIsNone(hook_state.tool_detail("X", "nada"))

    def test_session_end_removes_file(self):
        hook_state.handle("SessionStart", {"session_id": "gone"})
        hook_state.handle("SessionEnd", {"session_id": "gone"})
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, "gone.json")))

    def test_bad_session_id_is_ignored(self):
        hook_state.handle("Stop", {"session_id": "../etc"})
        self.assertEqual(os.listdir(self.tmp.name), [])

    def test_main_never_fails_on_garbage_stdin(self):
        sys.stdin = io.StringIO("not json")
        try:
            self.assertEqual(hook_state.main(["Stop"]), 0)
        finally:
            sys.stdin = sys.__stdin__


class RenderTests(unittest.TestCase):
    def test_every_state_renders_small_240_gif(self):
        sample = {"five_hour": {"pct": 42}, "seven_day": {"pct": 91}}
        for state in ("working", "waiting", "done", "idle", "limit"):
            data = render.render_gif(state, sample, sessions=[{"name": "a", "state": "working", "tool": "Bash"}, {"name": "b", "state": "done", "tool": None}])
            img = Image.open(io.BytesIO(data))
            self.assertEqual(img.size, (240, 240), state)
            self.assertEqual(img.n_frames, len(render.frame_plan(state, sample)), state)
            self.assertLess(len(data), 200_000, state)

    def test_many_sessions_and_long_names_fit(self):
        sessions = [{"name": "nome-muito-comprido-de-projeto-" * 2, "state": "working", "tool": "github-enterprise", "activity": "x" * 80, "since": 99999}] * 7
        data = render.render_gif("waiting", None, sessions=[dict(sessions[0], state="waiting")] + sessions)
        self.assertEqual(Image.open(io.BytesIO(data)).size, (240, 240))
        data = render.render_gif("working", None, sessions=sessions)
        self.assertEqual(Image.open(io.BytesIO(data)).size, (240, 240))

    def test_missing_usage_renders(self):
        data = render.render_gif("idle", None)
        self.assertEqual(Image.open(io.BytesIO(data)).size, (240, 240))


class VisualStateTests(unittest.TestCase):
    def test_limit_replaces_idle_and_done_only(self):
        hot = {"seven_day": {"pct": 95}}
        self.assertEqual(render.visual_state("idle", hot), "limit")
        self.assertEqual(render.visual_state("done", hot), "limit")
        self.assertEqual(render.visual_state("working", hot), "working")
        self.assertEqual(render.visual_state("idle", {"seven_day": {"pct": 10}}), "idle")


class UsageParseTests(unittest.TestCase):
    def test_parse_rounds_and_keeps_reset(self):
        parsed = usage.parse_usage({"five_hour": {"utilization": 5.6, "resets_at": "x"}, "seven_day": {"utilization": 21.0}})
        self.assertEqual(parsed["five_hour"], {"pct": 6, "resets_at": "x"})
        self.assertEqual(parsed["seven_day"]["pct"], 21)

    def test_parse_missing_window(self):
        self.assertIsNone(usage.parse_usage({})["five_hour"]["pct"])


if __name__ == "__main__":
    unittest.main()
