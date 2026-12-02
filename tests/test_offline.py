"""Offline checks of ZonTijd's logic. Run: python -m unittest discover tests"""

import json
import os
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import battery  # noqa: E402
import contract  # noqa: E402
import zontijd as z  # noqa: E402

BILL = {"YEAR_IMPORT_KWH": "2800", "YEAR_EXPORT_KWH": "2400", "KWP": "4.3"}


def day_prices(day: date, fn) -> dict:
    h = datetime.combine(day, datetime.min.time(), z.TZ).astimezone(timezone.utc)
    out = {}
    while h.astimezone(z.TZ).date() == day:
        local = h.astimezone(z.TZ)
        out[local] = fn(local.hour)
        h += timedelta(hours=1)
    return out


class Settings(unittest.TestCase):
    def setUp(self):
        z.SETTINGS = {}

    def test_day_night_bands_wrap_midnight(self):
        z.SETTINGS = {"CONTRACT": "dayNight", "TOU_RATES": "23-7=0.21,*=0.27"}
        table, default = z.rate_table()
        self.assertEqual(table[23], 0.21)
        self.assertEqual(table[0], 0.21)
        self.assertEqual(table[6], 0.21)
        self.assertNotIn(7, table)
        self.assertEqual(default, 0.27)

    def test_contract_names(self):
        for raw, want in [("dynamic", "dynamic"), ("dayNight", "tou"), ("day-night", "tou"), ("fixed", "fixed"), ("vast", "fixed"), ("", "dynamic")]:
            z.SETTINGS = {"CONTRACT": raw}
            self.assertEqual(z.contract(), want, raw)

    def test_comma_decimals_in_settings(self):
        z.SETTINGS = {"FIXED_PRICE": "0,25"}
        self.assertEqual(z.env_float("FIXED_PRICE", 0), 0.25)

    def test_energy_tax_follows_year(self):
        self.assertEqual(z.energy_tax_for(date(2026, 12, 31)), 0.0916)
        self.assertEqual(z.energy_tax_for(date(2027, 1, 1)), 0.0880)

    def test_supplier_presets_and_override(self):
        z.SETTINGS = {"SUPPLIER": "tibber"}
        t = z.tariff_from_env(date(2027, 3, 1))
        self.assertFalse(t.net_metering)
        self.assertAlmostEqual(t.markup, 0.0149)
        self.assertAlmostEqual(t.solar_value(0.10), 0.10 - 0.0149)
        z.SETTINGS = {"SUPPLIER": "tibber", "SUPPLIER_MARKUP": "0.03"}
        self.assertAlmostEqual(z.tariff_from_env(date(2027, 3, 1)).markup, 0.03)

    def test_fixed_contract_export_after_2027(self):
        z.SETTINGS = {"CONTRACT": "fixed", "SUPPLIER": "eneco"}
        self.assertAlmostEqual(z.tariff_from_env(date(2027, 3, 1)).solar_value(0.10), 0.0468)

    def test_net_metering_until_2027(self):
        t = z.tariff_from_env(date(2026, 12, 2))
        self.assertTrue(t.net_metering)
        self.assertAlmostEqual(t.solar_value(0.1), t.import_price(0.1))

    def test_fixed_rates_round_trip_to_all_in(self):
        z.SETTINGS = {"CONTRACT": "dayNight", "TOU_RATES": "1-6=0.1998,*=0.2701"}
        t = z.tariff_from_env(date(2026, 12, 2))
        p = day_prices(date(2026, 12, 3), lambda h: 0)
        prices = z.contract_prices(min(p), max(p), t)
        self.assertAlmostEqual(t.import_price(prices[min(p) + timedelta(hours=2)]), 0.1998, places=6)
        self.assertAlmostEqual(t.import_price(prices[min(p) + timedelta(hours=12)]), 0.2701, places=6)


class Planning(unittest.TestCase):
    def setUp(self):
        z.SETTINGS = {"APPLIANCES": "washer,dryer,dishwasher,ev", "LANGUAGE": "nl"}
        self.day = date(2026, 12, 3)
        self.t = z.tariff_from_env(date(2026, 12, 2))

    def test_dryer_after_washer_and_cheapest_ev(self):
        prices = day_prices(self.day, lambda h: 0.30 if 17 <= h < 21 else 0.05 if h < 5 else 0.15)
        slots = z.choose_slots(z.appliances_from_env(), prices, {}, self.t)
        w, d = slots["washer"], slots["dryer"]
        self.assertGreaterEqual(d.start, w.start + timedelta(hours=w.hours))
        self.assertGreaterEqual(w.start.hour, 7)
        self.assertEqual(slots["ev"].start.hour, 0)
        self.assertGreater(z.possible_saving(z.appliances_from_env(), prices, {}, self.t), 0)

    def test_message_mentions_every_appliance(self):
        prices = day_prices(self.day, lambda h: 0.10 + h / 100)
        msg = z.build_message(self.day, z.appliances_from_env(), prices, {}, self.t)
        for word in ("Wasmachine", "Droger", "Vaatwasser", "Auto laden", "Liever niet"):
            self.assertIn(word, msg)

    def test_flat_price_without_sun_has_no_fake_times(self):
        prices = day_prices(self.day, lambda h: 0.10)
        msg = z.build_message(self.day, z.appliances_from_env(), prices, {}, self.t)
        self.assertNotIn("Wasmachine", msg)
        self.assertIn("maakt niet uit", msg)

    def test_negative_prices_flagged(self):
        z.SETTINGS["CONTRACT"] = "dynamic"
        prices = day_prices(self.day, lambda h: -0.02 if 12 <= h < 14 else 0.10)
        msg = z.build_message(self.day, z.appliances_from_env(), prices, {}, self.t)
        self.assertIn("12:00–14:00", msg)

    def test_daylight_saving_days(self):
        for d in (date(2027, 3, 28), date(2027, 10, 31)):   # 23-hour and 25-hour days
            prices = day_prices(d, lambda h: 0.10 + h / 100)
            # 23 hours in spring; in autumn the repeated 02:00 hour shares one entry (Python treats
            # both 02:00s as the same local time), which only averages that one night hour.
            self.assertIn(len(prices), (23, 24))
            self.assertIn("Wasmachine", z.build_message(d, z.appliances_from_env(), prices, {}, self.t))

    def test_dutch_decimal_comma(self):
        self.assertEqual(z.localize("€0.19 en 3.5 u, 07:00"), "€0,19 en 3,5 u, 07:00")
        z.SETTINGS["LANGUAGE"] = "en"
        self.assertEqual(z.localize("€0.19"), "€0.19")

    def test_english(self):
        z.SETTINGS["LANGUAGE"] = "en"
        prices = day_prices(self.day, lambda h: 0.10 + h / 100)
        msg = z.build_message(self.day, z.appliances_from_env(), prices, {}, self.t)
        self.assertIn("Washer", msg)
        self.assertIn("Thursday", msg)


class Files(unittest.TestCase):
    def test_friends_loader_skips_broken_files(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "jan.json"), "w") as fh:
                json.dump({"NTFY_TOPIC": "zontijd-x", "KWP": 4.3}, fh)
            with open(os.path.join(d, "broken.json"), "w") as fh:
                fh.write("{oops")
            friends = z.load_friends(d)
        self.assertEqual([n for n, _ in friends], ["jan"])
        self.assertEqual(friends[0][1]["KWP"], "4.3")

    def test_savings_log_and_month_summary(self):
        z.SETTINGS = {"LANGUAGE": "nl"}
        with tempfile.TemporaryDirectory() as d:
            old = z.DATA_DIR
            z.DATA_DIR = d
            try:
                z.log_saving("jan", date(2026, 11, 3), 0.41, 3)
                z.log_saving("jan", date(2026, 11, 4), 0.22, 3)
                z.log_saving("jan", date(2026, 11, 4), 0.30, 3)   # same day again replaces
                text = z.month_summary("jan", 2026, 11)
            finally:
                z.DATA_DIR = old
        self.assertIn("€0.71", text)
        self.assertIn("2 dagen", text)


class Checks(unittest.TestCase):
    def test_typical_year_matches_bill(self):
        use_day, solar = battery.fit_year(2800, 2400, 3760)
        imp, exp = battery.year_totals(use_day, solar)
        self.assertAlmostEqual(imp, 2800, delta=30)
        self.assertAlmostEqual(exp, 2400, delta=30)

    def test_battery_report(self):
        z.SETTINGS = dict(BILL, CONTRACT="dynamic", SUPPLIER="tibber")
        c = battery.yearly_check()
        self.assertGreater(c["loss"], 100)
        for r in c["results"]:
            self.assertGreater(r["saving"], 0)
        self.assertIn("2027", battery.build_report(c))
        z.SETTINGS = {}
        self.assertIn("YEAR_IMPORT_KWH", battery.build_report(battery.yearly_check()))

    def test_contract_check_orders_make_sense(self):
        for kind in ("dynamic", "dayNight", "fixed"):
            z.SETTINGS = dict(BILL, CONTRACT=kind, FIXED_PRICE="0.26")
            c = contract.check()
            self.assertGreater(c["dyn_hi"], c["dyn"], kind)
            self.assertGreater(c["dyn"], c["dyn_tips"], kind)
            self.assertIn("👉", contract.build_report(c))


if __name__ == "__main__":
    unittest.main()
