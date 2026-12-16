import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import claude_status_daemon as daemon  # noqa: E402

LONG_IDLE = daemon.CLOCK_AFTER_IDLE + 1


class CardWantedTests(unittest.TestCase):
    def test_card_wanted_only_claude_always_even_after_long_idle(self):
        self.assertTrue(daemon.card_wanted(2, waiting=0, idle_s=2 * 3600))

    def test_card_wanted_never_in_clock_or_gif_only(self):
        for mode in (0, 1):
            self.assertFalse(daemon.card_wanted(mode, waiting=1, idle_s=0))

    def test_card_wanted_call_modes_only_while_someone_waits(self):
        for mode in (3, 4):
            self.assertTrue(daemon.card_wanted(mode, waiting=1, idle_s=0))
            self.assertFalse(daemon.card_wanted(mode, waiting=0, idle_s=0))

    def test_card_wanted_unknown_mode_keeps_old_idle_rule(self):
        self.assertTrue(daemon.card_wanted(None, waiting=0, idle_s=0))
        self.assertFalse(daemon.card_wanted(None, waiting=0, idle_s=LONG_IDLE))


if __name__ == "__main__":
    unittest.main()
