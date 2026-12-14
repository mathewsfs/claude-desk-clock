import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import status  # noqa: E402

NOW = 1_000_000.0


def rec(state, age=0, activity_age=None):
    record = {"state": state, "ts": NOW - age}
    if activity_age is not None:
        record["activity"] = NOW - activity_age
    return record


class AggregateTests(unittest.TestCase):
    def test_no_sessions_is_idle(self):
        self.assertEqual(status.aggregate([], NOW).state, "idle")

    def test_waiting_wins_over_working(self):
        summary = status.aggregate([rec("working"), rec("waiting")], NOW)
        self.assertEqual(summary.state, "waiting")
        self.assertEqual(summary.working, 1)
        self.assertEqual(summary.waiting, 1)

    def test_working_wins_over_done(self):
        self.assertEqual(status.aggregate([rec("done"), rec("working")], NOW).state, "working")

    def test_done_expires_to_idle(self):
        self.assertEqual(status.aggregate([rec("done", age=status.DONE_TTL + 1)], NOW).state, "idle")
        self.assertEqual(status.aggregate([rec("done", age=status.DONE_TTL - 1)], NOW).state, "done")

    def test_dead_working_session_is_ignored(self):
        self.assertEqual(status.aggregate([rec("working", age=status.WORKING_TTL + 1)], NOW).state, "idle")

    def test_transcript_activity_keeps_working_alive(self):
        record = rec("working", age=status.WORKING_TTL + 100, activity_age=10)
        self.assertEqual(status.aggregate([record], NOW).state, "working")

    def test_done_sessions_keep_counting_while_another_works(self):
        summary = status.aggregate([rec("working"), rec("done", age=status.DONE_TTL + 60), rec("done", age=5)], NOW)
        self.assertEqual(summary.state, "working")
        self.assertEqual(summary.counts, {"working": 1, "waiting": 0, "done": 2})

    def test_stale_session_leaves_scoreboard(self):
        summary = status.aggregate([rec("working"), rec("done", age=status.STALE_TTL + 1)], NOW)
        self.assertEqual(summary.counts["done"], 0)
        self.assertEqual(summary.total, 1)

    def test_sessions_list_sorted_and_labeled(self):
        records = [
            dict(rec("done", age=status.DONE_TTL + 60), cwd="/x/wa-ha-mat", session_id="1"),
            dict(rec("working"), cwd="/x/acme/app/.maestri/roles/abc", session_id="2", tool="mcp__bitrix24__call"),
            dict(rec("waiting"), cwd="/x/painel", session_id="3"),
        ]
        sessions = status.aggregate(records, NOW).sessions
        self.assertEqual([s["state"] for s in sessions], ["waiting", "working", "done"])
        self.assertEqual(sessions[1]["name"], "app")
        self.assertEqual(sessions[1]["tool"], "bitrix24")
        self.assertIsNone(sessions[2]["tool"])

    def test_tool_key_separate_from_key(self):
        a = status.aggregate([dict(rec("working"), tool="Bash")], NOW)
        b = status.aggregate([dict(rec("working"), tool="Edit")], NOW)
        self.assertEqual(a.key, b.key)
        self.assertNotEqual(a.tool_key, b.tool_key)

    def test_activity_text(self):
        self.assertEqual(status.activity_text({"state": "working", "tool": "Edit", "detail": "Hero.tsx"}), "Editando Hero.tsx")
        self.assertEqual(status.activity_text({"state": "working", "tool": "Bash", "detail": "npm test"}), "Bash · npm test")
        self.assertEqual(status.activity_text({"state": "working", "tool_full": "mcp__bitrix24__call"}), "bitrix24 · call")
        self.assertEqual(status.activity_text({"state": "working"}), "Pensando")
        self.assertEqual(status.activity_text({"state": "waiting", "notification_type": "permission_prompt"}), "Pediu permissão")
        self.assertEqual(status.activity_text({"state": "done"}), "Pronto")

    def test_since_uses_turn_start_when_working(self):
        record = dict(rec("working", age=5), turn_started=NOW - 300, cwd="/p")
        session = status.aggregate([record], NOW).sessions[0]
        self.assertAlmostEqual(session["since"], 300, delta=1)

    def test_key_changes_with_count(self):
        one = status.aggregate([rec("working")], NOW).key
        two = status.aggregate([rec("working"), rec("working")], NOW).key
        self.assertNotEqual(one, two)


if __name__ == "__main__":
    unittest.main()
