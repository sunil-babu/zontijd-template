"""Email alerts next to ntfy: each household (owner or friend) picks ntfy, email or both."""

import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import mail  # noqa: E402
import zontijd as z  # noqa: E402


class MailChoice(unittest.TestCase):
    def setUp(self):
        self.ntfy, self.posts = [], []
        self.patches = [mock.patch.object(z, "send_ntfy", lambda topic, text, server="", title="": self.ntfy.append(topic)),
                        mock.patch.object(mail, "_post", lambda url, body, h: self.posts.append((url, body)) or {"sent": True})]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()

    def send(self, settings):
        z.SETTINGS = settings
        return z.notify("⚡ ZonTijd for Thursday\nWasher 13:00")

    def test_ntfy_only_is_unchanged(self):
        self.assertTrue(self.send({"NTFY_TOPIC": "t1", "MAIL_API": "https://w", "MAIL_TOKEN": "x"}))
        self.assertEqual((self.ntfy, self.posts), (["t1"], []))

    def test_email_only(self):
        self.assertTrue(self.send({"ALERTS": "email", "EMAIL": "jan@x.nl", "NTFY_TOPIC": "t1",
                                   "MAIL_API": "https://w", "MAIL_TOKEN": "x", "LANGUAGE": "en"}))
        self.assertEqual(self.ntfy, [])
        url, body = self.posts[0]
        self.assertEqual((url, body["to"], body["lang"]), ("https://w/api/mail", "jan@x.nl", "en"))
        self.assertEqual(body["subject"], "ZonTijd: ⚡ ZonTijd for Thursday")

    def test_both(self):
        self.send({"ALERTS": "both", "EMAIL": "jan@x.nl", "NTFY_TOPIC": "t1", "RESEND_KEY": "re_x", "MAIL_FROM": "Z <z@z.nl>"})
        self.assertEqual(self.ntfy, ["t1"])
        self.assertEqual(self.posts[0][0], "https://api.resend.com/emails")

    def test_email_without_a_sender_sends_nothing(self):
        self.assertFalse(self.send({"ALERTS": "email", "EMAIL": "jan@x.nl"}))

    def test_friends_share_the_owners_mail_setup_not_their_address(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(z, "DATA_DIR", d), mock.patch.dict(os.environ, {
                "GITHUB_EVENT_NAME": "workflow_dispatch", "ALL_VARS": json.dumps({"MAIL_API": "https://w"}), "MAIL_TOKEN": "tok", "EMAIL": "owner@x.nl",
                "NTFY_TOPIC": "owner"}), mock.patch.object(z, "run_household", lambda label: self.posts.append(dict(z.SETTINGS)) or True):
            with open(os.path.join(d, "jan.json"), "w") as fh:
                json.dump({"ALERTS": "email", "EMAIL": "jan@x.nl"}, fh)
            real = z.load_friends
            with mock.patch.object(z, "load_friends", lambda: real(d)):
                z.main()
        owner, jan = self.posts
        self.assertEqual(owner["EMAIL"], "owner@x.nl")
        self.assertEqual((jan["EMAIL"], jan["MAIL_TOKEN"], jan["MAIL_API"]), ("jan@x.nl", "tok", "https://w"))
        self.assertNotIn("NTFY_TOPIC", jan)


class EmptyRepo(unittest.TestCase):
    def test_no_household_yet_is_not_a_failed_run(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"ALL_VARS": "{}", "NTFY_TOPIC": "", "EMAIL": ""}), \
                mock.patch.object(z, "run_household", lambda label: False):
            real = z.load_friends
            with mock.patch.object(z, "load_friends", lambda: real(d)):
                self.assertEqual(z.main(), 0)


if __name__ == "__main__":
    unittest.main()
