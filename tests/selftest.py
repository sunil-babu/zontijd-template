#!/usr/bin/env python3
"""Live self-test: fetches real prices, solar and weather and prints sample messages for each
contract type in Dutch and English. Sends nothing. Run: python tests/selftest.py"""

import os
import sys
from datetime import date, datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import battery  # noqa: E402
import contract  # noqa: E402
import zontijd as z  # noqa: E402

problems = []


def check(ok: bool, what: str) -> None:
    print(("OK   " if ok else "FAIL ") + what)
    if not ok:
        problems.append(what)


now = datetime.now(z.TZ)
day = now.date() + timedelta(days=1) if now.hour >= 14 else now.date()
start = datetime.combine(day, datetime.min.time(), z.TZ)
end = start + timedelta(days=1) - timedelta(seconds=1)

sources = {}
for name, fn in (("EnergyZero", z.fetch_energyzero), ("Frank Energie", z.fetch_frank),
                 ("Energy-Charts", z.fetch_energy_charts)):
    try:
        sources[name] = {h: p for h, p in fn(start, end).items() if h.date() == day}
    except Exception as exc:
        print(f"     {name} failed: {exc}")
        sources[name] = {}
    p = sources[name]
    check(len(p) >= 23, f"{name}: {len(p)} hourly prices for {day}")
    if p:
        lo, hi, avg = min(p.values()), max(p.values()), sum(p.values()) / len(p)
        print(f"     market excl. VAT: min €{lo:.3f}, avg €{avg:.3f}, max €{hi:.3f} per kWh")
        check(-0.5 < avg < 1.0, f"{name}: average market price looks like EUR/kWh")
a = sources["EnergyZero"]
for other in ("Frank Energie", "Energy-Charts"):
    b = sources[other]
    common = set(a) & set(b)
    if common:
        diff = max(abs(a[h] - b[h]) for h in common)
        check(diff < 0.02, f"EnergyZero and {other} agree (largest gap €{diff:.3f}/kWh)")
working = [n for n, p in sources.items() if len(p) >= 23]
problems[:] = [p for p in problems if "hourly prices" not in p] if len(working) >= 2 else problems
check(len(working) >= 2, f"At least two price sources work ({', '.join(working) or 'none'})")
prices = a or sources["Frank Energie"] or sources["Energy-Charts"]

try:
    solar = z.fetch_solar_kw(52.37, 4.90, 35, 0, 4.0)
    kwh = sum(v for h, v in solar.items() if h.date() == day)
    check(kwh >= 0 and len(solar) > 0, f"Forecast.Solar: {kwh:.1f} kWh expected for 4 kWp in Amsterdam")
except Exception as exc:
    solar = {}
    print(f"     Forecast.Solar failed: {exc} (the daily message still works without it)")
try:
    weather = z.fetch_weather(52.37, 4.90, day)
    check(weather is not None, f"Open-Meteo weather: {weather}")
except Exception as exc:
    weather = None
    print(f"     Open-Meteo failed: {exc} (the daily message still works without it)")

bill = {"YEAR_IMPORT_KWH": "2800", "YEAR_EXPORT_KWH": "2400", "KWP": "4.0"}
for lang in ("nl", "en"):
    for cfg in ({"CONTRACT": "dynamic", "SUPPLIER": "tibber"},
                {"CONTRACT": "dayNight", "TOU_RATES": "23-7=0.21,*=0.27", "DYNAMIC_FROM": "2027-02-01"},
                {"CONTRACT": "fixed", "FIXED_PRICE": "0.26", "SUPPLIER": "eneco"}):
        z.SETTINGS = {**bill, **cfg, "LANGUAGE": lang, "APPLIANCES": "washer,dryer,dishwasher,ev"}
        t = z.tariff_from_env(now.date())
        p = prices if z.contract() == "dynamic" else z.fetch_market_prices(start, end, t)
        msg = z.localize(z.build_message(day, z.appliances_from_env(), p, solar, t, weather))
        print(f"\n--- {lang} {cfg['CONTRACT']}\n{msg}")
        check(len(msg.splitlines()) >= 2, f"{lang} {cfg['CONTRACT']}: message built")
    z.SETTINGS = {**bill, "CONTRACT": "dayNight", "LANGUAGE": lang}
    print("\n" + z.localize(battery.build_report(battery.yearly_check())))
    print("\n" + z.localize(contract.build_report(contract.check())))

print(f"\n{'All checks passed.' if not problems else 'Problems: ' + '; '.join(problems)}")
sys.exit(1 if problems else 0)
