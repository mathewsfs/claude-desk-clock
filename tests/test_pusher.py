import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import claude_status_daemon as daemon  # noqa: E402
import clock_api  # noqa: E402

NOW = 1_800_000_000.0


class FakeApi:
    ClockError = clock_api.ClockError

    def __init__(self, keep_error=None):
        self.calls = []
        self.keep_error = keep_error

    def card_put(self, data, ttl, urgent=False):
        self.calls.append(("put", ttl) + (("urgent",) if urgent else ()))

    def card_keep(self, ttl):
        self.calls.append(("keep", ttl))
        if self.keep_error:
            raise self.keep_error

    def card_clear(self):
        self.calls.append(("clear",))


class PusherTests(unittest.TestCase):
    def test_push_sends_card_once_without_toggles(self):
        api = FakeApi()
        pusher = daemon.Pusher(api)
        pusher.push(b"GIF89a", NOW)
        self.assertEqual([("put", daemon.CARD_TTL)], api.calls)
        self.assertEqual(NOW, pusher.last_upload)

    def test_push_marks_urgent_when_waiting(self):
        api = FakeApi()
        daemon.Pusher(api).push(b"GIF89a", NOW, urgent=True)
        self.assertEqual([("put", daemon.CARD_TTL, "urgent")], api.calls)

    def test_keep_alive_only_after_interval(self):
        api = FakeApi()
        pusher = daemon.Pusher(api)
        pusher.push(b"GIF89a", NOW)
        self.assertFalse(pusher.keep_alive(NOW + daemon.KEEP_EVERY - 1))
        self.assertTrue(pusher.keep_alive(NOW + daemon.KEEP_EVERY))
        self.assertEqual([("put", daemon.CARD_TTL), ("keep", daemon.CARD_TTL)], api.calls)
        self.assertFalse(pusher.keep_alive(NOW + daemon.KEEP_EVERY + 1))

    def test_keep_alive_does_nothing_without_card(self):
        api = FakeApi()
        pusher = daemon.Pusher(api)
        self.assertFalse(pusher.keep_alive(NOW))
        self.assertEqual([], api.calls)

    def test_expired_card_forces_new_push(self):
        api = FakeApi(keep_error=clock_api.ClockError(404, "sem cartão ativo"))
        pusher = daemon.Pusher(api)
        pusher.push(b"GIF89a", NOW)
        pusher.last_key = ("chave",)
        self.assertFalse(pusher.keep_alive(NOW + daemon.KEEP_EVERY))
        self.assertIsNone(pusher.last_key)
        self.assertFalse(pusher.showing)

    def test_clear_removes_card(self):
        api = FakeApi()
        pusher = daemon.Pusher(api)
        pusher.push(b"GIF89a", NOW)
        pusher.clear()
        self.assertEqual(("clear",), api.calls[-1])
        self.assertFalse(pusher.showing)


if __name__ == "__main__":
    unittest.main()
