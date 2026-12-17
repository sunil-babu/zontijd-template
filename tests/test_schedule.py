"""Daily run timing: too early (no prices yet) is green, backups only send what's missing."""

import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import zontijd as z  # noqa: E402


class Schedule(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patches = [mock.patch.object(z, "DATA_DIR", self.tmp.name),
                        mock.patch.object(z, "load_friends", lambda: [("jan", {"NTFY_TOPIC": "t-jan"}), ("anna", {"NTFY_TOPIC": "t-anna"})]),
                        mock.patch.dict(os.environ, {"ALL_VARS": "{}", "NTFY_TOPIC": "", "EMAIL": "", "GITHUB_EVENT_NAME": "schedule"})]
        for p in self.patches:
            p.start()
        self.calls = []

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def run_main(self, results, utc_hour):
        def fake(label):
            self.calls.append(label)
            return results[label]

        class Clock(datetime):
            @classmethod
            def now(cls, tz=None):
                t = datetime(2026, 12, 17, utc_hour, 5, tzinfo=timezone.utc)
                return t.astimezone(tz) if tz else t
        with mock.patch.object(z, "run_household", fake), mock.patch.object(z, "datetime", Clock):
            return z.main()

    def test_too_early_is_green_and_a_later_run_sends(self):
        self.assertEqual(self.run_main({"jan": None, "anna": None}, 11), 0)
        self.assertEqual(self.run_main({"jan": True, "anna": None}, 13), 0)
        self.calls.clear()
        self.assertEqual(self.run_main({"jan": True, "anna": True}, 15), 0)
        self.assertEqual(self.calls, ["anna"])                 # jan already got it

    def test_still_no_prices_at_the_last_try_is_red(self):
        self.assertEqual(self.run_main({"jan": None, "anna": None}, 17), 1)

    def test_everyone_failing_is_red(self):
        self.assertEqual(self.run_main({"jan": False, "anna": False}, 13), 1)

    def test_test_button_always_sends(self):
        self.run_main({"jan": True, "anna": True}, 13)
        self.calls.clear()
        with mock.patch.dict(os.environ, {"GITHUB_EVENT_NAME": "workflow_dispatch"}):
            self.run_main({"jan": True, "anna": True}, 14)
        self.assertEqual(self.calls, ["jan", "anna"])


if __name__ == "__main__":
    unittest.main()
