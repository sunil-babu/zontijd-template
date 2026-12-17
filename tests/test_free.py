"""Free sign-ups from zontijd.nl and the shared solar/weather fetches (offline)."""
import io
import json
import os
import sys
import unittest
from contextlib import redirect_stderr
from datetime import datetime
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import zontijd as z  # noqa: E402


class FakeResp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class SolarPerAreaTest(unittest.TestCase):
    def setUp(self):
        z.solar_per_kwp.cache_clear()
        z.weather_for_area.cache_clear()

    def test_neighbours_share_one_request_and_scale_by_kwp(self):
        calls = []
        def fake(url, body=None):
            calls.append(url)
            return {"result": {"2026-12-18 13:00:00": 500}}
        with mock.patch.object(z, "http_json", fake):
            a = z.fetch_solar_kw(52.264, 4.631, 35, 30, 4.3)
            b = z.fetch_solar_kw(52.27, 4.62, 37, 28, 2.0)
        self.assertEqual(len(calls), 1)
        self.assertTrue(calls[0].endswith("/52.3/4.6/35/30/1"))
        self.assertAlmostEqual(list(a.values())[0], 0.5 * 4.3)
        self.assertAlmostEqual(list(b.values())[0], 0.5 * 2.0)

    def test_open_meteo_takes_over_when_forecast_solar_says_no(self):
        def fake(url, body=None):
            if "forecast.solar" in url:
                raise RuntimeError("HTTP 429 from api.forecast.solar: rate limit")
            self.assertIn("global_tilted_irradiance", url)
            self.assertIn("azimuth=30", url)
            return {"hourly": {"time": ["2026-12-18T13:00", "2026-12-18T14:00"], "global_tilted_irradiance": [400, None]}}
        with mock.patch.object(z, "http_json", fake), redirect_stderr(io.StringIO()):
            out = z.fetch_solar_kw(52.26, 4.63, 35, 30, 2.0)
        self.assertEqual(list(out), [datetime(2026, 12, 18, 12, tzinfo=z.TZ)])   # value covers 12:00-13:00
        self.assertAlmostEqual(out[datetime(2026, 12, 18, 12, tzinfo=z.TZ)], 0.4 * z.PERFORMANCE_RATIO * 2.0)

    def test_weather_once_per_area(self):
        calls = []
        def fake(url, body=None):
            calls.append(url)
            return {"daily": {"time": ["2026-12-18"], "weather_code": [3], "temperature_2m_max": [7],
                              "precipitation_sum": [0], "sunshine_duration": [3600]}}
        day = datetime(2026, 12, 18).date()
        with mock.patch.object(z, "http_json", fake):
            z.fetch_weather(52.264, 4.631, day)
            z.fetch_weather(52.27, 4.62, day)
        self.assertEqual(len(calls), 1)


class SignupsTest(unittest.TestCase):
    owner = {"MAIL_API": "https://zontijd-plus.x.workers.dev/", "MAIL_TOKEN": "tok"}

    def test_reads_every_page_and_adds_email_and_manage_link(self):
        pages = [{"users": [{"id": "a" * 32, "email": "jan@example.nl", "lang": "nl", "cfg": {"CONTRACT": "dynamic", "ALERTS": "email"}}], "cursor": "c2"},
                 {"users": [{"id": "b" * 32, "email": "ann@example.nl", "lang": "en", "cfg": {"LANGUAGE": "en"}}], "cursor": None}]
        seen = []
        def fake(req, timeout=30):
            seen.append((req.full_url, req.get_header("Authorization")))
            return FakeResp(json.dumps(pages[len(seen) - 1]).encode())
        with mock.patch.object(z.urllib.request, "urlopen", fake), redirect_stderr(io.StringIO()):
            got = z.load_signups(self.owner)
        self.assertEqual(seen[0], ("https://zontijd-plus.x.workers.dev/api/free/active", "Bearer tok"))
        self.assertTrue(seen[1][0].endswith("?cursor=c2"))
        self.assertEqual([g[0] for g in got], ["free-aaaaaaaaaaaa", "free-bbbbbbbbbbbb"])
        self.assertEqual(got[0][1]["EMAIL"], "jan@example.nl")
        self.assertEqual(got[0][1]["MANAGE_URL"], "https://zontijd.nl/tips/")
        self.assertEqual(got[1][1]["LANGUAGE"], "en")

    def test_switched_off_or_not_set_up_means_none(self):
        self.assertEqual(z.load_signups({}), [])
        self.assertEqual(z.load_signups({**self.owner, "FREE_SIGNUPS": "off"}), [])
        def closed(req, timeout=30):
            raise z.urllib.error.HTTPError(req.full_url, 503, "off", {}, io.BytesIO(b"{}"))
        err = io.StringIO()
        with mock.patch.object(z.urllib.request, "urlopen", closed), redirect_stderr(err):
            self.assertEqual(z.load_signups(self.owner), [])
        self.assertEqual(err.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
