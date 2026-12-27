"""Refused emails: the owner gets a warning, the run is red, and a backup run tries only the missing ones."""

import io
import os
import sys
import tempfile
import unittest
import urllib.error
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import mail  # noqa: E402
import zontijd as z  # noqa: E402

FRIENDS = [(n, {"ALERTS": "email", "EMAIL": f"{n}@x.nl"}) for n in ("jan", "anna", "piet")]


class Refused(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.tried, self.warnings, self.answers = [], [], {}
        env = {"ALL_VARS": '{"MAIL_API": "https://w"}', "MAIL_TOKEN": "tok", "NTFY_TOPIC": "", "EMAIL": "",
               "FREE_SIGNUPS": "off", "WARN_TOPIC": "owner", "GITHUB_EVENT_NAME": "schedule"}
        for p in (mock.patch.object(z, "DATA_DIR", self.tmp.name),
                  mock.patch.object(z, "load_friends", lambda: FRIENDS),
                  mock.patch.object(z, "load_signups", lambda owner: []),
                  mock.patch.object(z, "run_household", lambda label: z.notify("plan")),
                  mock.patch.object(z, "send_ntfy", lambda topic, text, server="", title="": self.warnings.append((topic, text))),
                  mock.patch.object(mail, "_post", self.post),
                  mock.patch.dict(os.environ, env)):
            p.start()
            self.addCleanup(p.stop)

    def post(self, url, body, headers):
        name = body["to"].split("@")[0]
        self.tried.append(name)
        answer = self.answers.get(name, {"sent": True})
        if isinstance(answer, Exception):
            raise answer
        return answer

    def run_main(self, utc_hour):
        class Clock(datetime):
            @classmethod
            def now(cls, tz=None):
                t = datetime(2026, 12, 28, utc_hour, 5, tzinfo=timezone.utc)
                return t.astimezone(tz) if tz else t
        self.tried.clear()
        self.out = io.StringIO()
        with mock.patch.object(z, "datetime", Clock), redirect_stdout(self.out), redirect_stderr(self.out):
            return z.main()

    def test_limit_reached_warns_first_and_last_and_is_red(self):
        self.answers = {"anna": {"sent": False, "reason": "mail_service_429"}, "piet": {"sent": False, "reason": "mail_service_429"}}
        self.assertEqual(self.run_main(13), 1)
        self.assertEqual(len(self.warnings), 1)
        topic, text = self.warnings[0]
        self.assertEqual(topic, "owner")
        self.assertIn("2 household(s)", text)
        self.assertIn("limit is reached", text)
        self.assertNotIn("@", text + self.out.getvalue())       # no addresses anywhere
        self.assertEqual(self.run_main(15), 1)
        self.assertEqual(self.tried, ["anna", "piet"])          # jan is not mailed twice
        self.assertEqual(len(self.warnings), 1)
        self.assertEqual(self.run_main(17), 1)
        self.assertEqual(len(self.warnings), 2)
        self.assertIn("last try", self.warnings[1][1])

    def test_backup_run_that_works_is_green_and_quiet(self):
        self.answers = {"anna": {"sent": False, "reason": "mail_service_500"}}
        self.assertEqual(self.run_main(13), 1)
        self.answers = {}
        self.assertEqual(self.run_main(15), 0)
        self.assertEqual(self.tried, ["anna"])
        self.assertEqual(len(self.warnings), 1)

    def test_all_well_or_unsubscribed_gives_no_warning(self):
        self.answers = {"anna": {"sent": False, "reason": "unsubscribed"}}
        self.assertEqual(self.run_main(13), 0)
        self.assertEqual(self.warnings, [])

    def test_mail_service_itself_down_or_refusing(self):
        self.answers = {"anna": urllib.error.HTTPError("https://w", 429, "no", {}, None), "piet": TimeoutError()}
        self.assertEqual(self.run_main(13), 1)
        self.assertIn("TimeoutError, mail_service_429", self.warnings[0][1])

    def test_without_a_topic_it_is_still_red(self):
        self.answers = {"anna": {"sent": False, "reason": "mail_service_429"}}
        with mock.patch.dict(os.environ, {"WARN_TOPIC": ""}):
            self.assertEqual(self.run_main(13), 1)
        self.assertEqual(self.warnings, [])


if __name__ == "__main__":
    unittest.main()
