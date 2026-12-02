#!/usr/bin/env python3
"""ZonTijd 2027 check: what you lose when net metering (salderen) ends, and whether a home
battery pays for itself. Works from the two numbers on your yearly energy bill, no meter needed:

  YEAR_IMPORT_KWH   electricity taken from the grid per year (afname / levering)
  YEAR_EXPORT_KWH   solar sent back per year (teruglevering)
  KWP or YEAR_SOLAR_KWH   your panels (optional; YEAR_SOLAR_KWH wins if you know it)

It builds a typical year hour by hour (sunny and grey days per month, a normal household
day pattern), tunes it so the yearly export matches your bill, and replays it through several
real batteries. The figures are estimates; a meter-based check (see the main ZonTijd) is better.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta

import zontijd as z

PRICES_CHECKED = "dec 2026"
MONTH_SHARE = [0.030, 0.045, 0.080, 0.115, 0.135, 0.135, 0.135, 0.115, 0.090, 0.060, 0.035, 0.025]
# Share of a day's household use per clock hour (typical Dutch home: morning bump, evening peak)
USE_SHAPE = [2.6, 2.3, 2.2, 2.1, 2.1, 2.4, 3.4, 4.6, 4.6, 4.0, 3.8, 3.8,
             4.0, 3.8, 3.7, 3.9, 4.6, 6.0, 7.2, 6.8, 6.0, 5.2, 4.2, 3.2]
USE_MONTH = [1.20, 1.12, 1.04, 0.96, 0.90, 0.86, 0.86, 0.88, 0.94, 1.02, 1.10, 1.18]  # winter uses more


@dataclass
class Battery:
    key: str
    name: str
    kwh: float             # usable capacity
    charge_w: float
    discharge_w: float
    eff: float             # round trip
    price: float           # EUR incl. VAT; installed ones incl. standard installation
    standby_w: float
    life_years: float


# Prices from makers' sites and Dutch comparison sites, Dec 2026.
# Override a price with BATTERY_PRICE_<KEY>, e.g. BATTERY_PRICE_MARSTEK=999.
CATALOGUE = [
    Battery("homewizard", "HomeWizard Plug-In Battery", 2.7, 800, 800, 0.80, 1095, 1, 10),
    Battery("marstek", "Marstek Venus E 3.0", 4.6, 2500, 800, 0.85, 1150, 5, 10),
    Battery("sessy", "Sessy 5 kWh", 5.0, 2200, 1700, 0.85, 3700, 10, 12),
    Battery("sessy10", "Sessy 10 kWh", 10.0, 3700, 3400, 0.85, 5399, 15, 12),
]

TEXT = {
    "title": {"nl": "🔋 ZonTijd 2027-check", "en": "🔋 ZonTijd 2027 check"},
    "missing": {"nl": "Vul YEAR_IMPORT_KWH en YEAR_EXPORT_KWH in (van je jaarafrekening) voor de batterij-check.",
                "en": "Set YEAR_IMPORT_KWH and YEAR_EXPORT_KWH (from your yearly bill) for the battery check."},
    "loss": {"nl": "Als salderen stopt (1 jan 2027) kost je teruglevering je ongeveer €{eur:.0f} per jaar extra.",
             "en": "When net metering ends (1 Jan 2027), your solar export costs you about €{eur:.0f} a year extra."},
    "shift": {"nl": "Zelf meer zonnestroom gebruiken (wassen, vaatwasser, auto overdag) wint daarvan het meeste terug, gratis.",
              "en": "Using more of your own solar (laundry, dishwasher, car in daytime) wins most of that back, for free."},
    "header": {"nl": "Met een thuisbatterij (schatting per jaar):", "en": "With a home battery (estimate per year):"},
    "row": {"nl": "• {name} (€{price:.0f}): ~€{save:.0f}/jaar, {pb}", "en": "• {name} (€{price:.0f}): ~€{save:.0f}/yr, {pb}"},
    "pb": {"nl": "terugverdiend in ~{y:.0f} jaar", "en": "pays back in ~{y:.0f} yr"},
    "nopb": {"nl": "verdient zich niet terug", "en": "doesn't pay back"},
    "best": {"nl": "👉 Beste keuze: {name}, terug in ~{y:.0f} jaar (levensduur {life:.0f}).",
             "en": "👉 Best fit: {name}, back in ~{y:.0f} years (expected life {life:.0f})."},
    "none": {"nl": "👉 Geen van deze verdient zich nu terug binnen de levensduur. Eerst slim verbruiken is goedkoper.",
             "en": "👉 None of these pays back within its life at today's prices. Shifting your use is cheaper for now."},
    "foot": {"nl": "Schatting op basis van je jaarcijfers en een gemiddeld zonjaar. Batterijprijzen incl. btw, {d}.",
             "en": "Estimate from your yearly figures and an average solar year. Battery prices incl. VAT, {d}."},
}


def t(key: str, **kw) -> str:
    return TEXT[key][z.lang()].format(**kw)


def catalogue() -> list[Battery]:
    out = []
    for b in CATALOGUE:
        raw = z.env_str(f"BATTERY_PRICE_{b.key.upper()}")
        out.append(replace(b, price=float(raw)) if raw else b)
    return out


# ---------------------------------------------------------------- typical year

def hour_shape(month: int) -> list[float]:
    """Share of a day's solar per local clock hour for a Dutch roof in `month` (sums to 1)."""
    daylen = 12 + 4.3 * math.sin(2 * math.pi * (month - 3.7) / 12)
    noon = 13.6 if 4 <= month <= 10 else 12.6          # summer time shifts the clock
    rise, sett = noon - daylen / 2, noon + daylen / 2
    w = [max(0.0, math.sin(math.pi * (h + 0.5 - rise) / (sett - rise))) if rise < h + 0.5 < sett else 0.0
         for h in range(24)]
    s = sum(w)
    return [x / s for x in w]


def typical_month(month: int, use_day: float, solar_year: float, use_shape: list[float] | None = None) -> dict:
    """Four days (sunny, grey, sunny, grey) of hourly (import, export) kWh for `month`."""
    s_day = solar_year * MONTH_SHARE[month - 1] / 30.4
    base = use_shape or USE_SHAPE
    shape, use = hour_shape(month), [x / sum(base) for x in base]
    start = datetime(2027, month, 1, tzinfo=z.TZ)
    out = {}
    for d, factor in enumerate((1.6, 0.4, 1.6, 0.4)):
        for h in range(24):
            net = use_day * USE_MONTH[month - 1] * use[h] - s_day * factor * shape[h]
            out[start + timedelta(days=d, hours=h)] = (max(0.0, net), max(0.0, -net))
    return out


def month_days(m: int) -> int:
    return (date(2027 + (m == 12), m % 12 + 1, 1) - date(2027, m, 1)).days


def year_totals(use_day: float, solar_year: float) -> tuple[float, float]:
    imp = exp = 0.0
    for m in range(1, 13):
        u = typical_month(m, use_day, solar_year)
        imp += sum(v[0] for v in u.values()) * month_days(m) / 4
        exp += sum(v[1] for v in u.values()) * month_days(m) / 4
    return imp, exp


def fit_year(import_kwh: float, export_kwh: float, solar_guess: float) -> tuple[float, float]:
    """Daily use and yearly solar so the typical year matches the bill's import and export."""
    use_day, solar = (import_kwh + max(solar_guess - export_kwh, 0)) / 365, max(solar_guess, export_kwh * 1.2)
    for _ in range(30):
        imp, exp = year_totals(use_day, solar)
        if exp > 0:
            solar *= (export_kwh / exp) ** 0.7
        if imp > 0:
            use_day *= (import_kwh / imp) ** 0.7
    return use_day, solar


def typical_prices(month: int) -> dict:
    """Day-ahead market prices by hour: cheap at night and (more so in summer) at midday."""
    night, eve = 0.08, 0.13
    mid = 0.02 if 4 <= month <= 9 else 0.07
    start = datetime(2027, month, 1, tzinfo=z.TZ)
    out = {}
    for d in range(4):
        for h in range(24):
            p = night if h < 6 else mid if 11 <= h < 16 else eve if 17 <= h < 22 else (night + eve) / 2
            out[start + timedelta(days=d, hours=h)] = p
    return out


def month_prices(month: int, tariff: z.Tariff, dynamic: bool) -> dict:
    if dynamic:
        return typical_prices(month)
    start = datetime(2027, month, 1, tzinfo=z.TZ)
    return z.contract_prices(start, start + timedelta(days=4) - timedelta(seconds=1), tariff)


# ---------------------------------------------------------------- battery simulation

def plan_grid_charging(day_hours: list[datetime], prices: dict, tr: z.Tariff, b: Battery) -> set[datetime]:
    """Cheapest hours of the day to charge from the grid, if the gap to the priciest hours pays."""
    if len(day_hours) < 12:
        return set()
    pi = {h: tr.import_price(prices[h]) for h in day_hours}
    n_dis = max(1, math.ceil(b.kwh / (b.discharge_w / 1000)))
    peak = sum(sorted(pi.values(), reverse=True)[:n_dis]) / n_dis
    n_ch = max(1, math.ceil(b.kwh / (b.charge_w / 1000)))
    cheap = sorted(day_hours, key=pi.get)[:n_ch]
    return {h for h in cheap if b.eff * peak - pi[h] > 0.01}


def simulate(usage: dict, prices: dict, tr: z.Tariff, b: Battery) -> dict:
    """Replay hourly (import, export) kWh with battery b. Returns money totals."""
    e_in = e_out = b.eff ** 0.5
    ch_kw, dis_kw = b.charge_w / 1000, b.discharge_w / 1000
    hours = sorted(h for h in usage if h in prices)
    by_day: dict[date, list[datetime]] = {}
    for h in hours:
        by_day.setdefault(h.date(), []).append(h)
    soc = without = with_ = 0.0
    for _, hs in sorted(by_day.items()):
        grid_hours = plan_grid_charging(hs, prices, tr, b)
        export_after, acc = {}, 0.0
        for h in reversed(hs):
            export_after[h] = acc
            acc += usage[h][1]
        for h in hs:
            imp0, exp0 = usage[h]
            imp, exp = imp0, exp0
            pi, ps = tr.import_price(prices[h]), tr.solar_value(prices[h])
            c = min(exp, ch_kw, (b.kwh - soc) / e_in)       # store solar instead of sending it back
            soc += c * e_in
            exp -= c
            if h in grid_hours:
                room = max(0.0, b.kwh - soc - export_after[h] * e_in)   # leave room for later sun
                g = min(ch_kw - c, room / e_in)
                if g > 0:
                    soc += g * e_in
                    imp += g
            else:
                d = min(imp, dis_kw, soc * e_out)              # cover what the house draws
                soc -= d / e_out
                imp -= d
            without += imp0 * pi - exp0 * ps
            with_ += imp * pi - exp * ps
        with_ += b.standby_w / 1000 * len(hs) * sum(tr.import_price(prices[h]) for h in hs) / len(hs)
    return {"saving": without - with_, "days": len(by_day)}


# ---------------------------------------------------------------- report

def yearly_check() -> dict | None:
    imp, exp = z.env_float("YEAR_IMPORT_KWH", 0), z.env_float("YEAR_EXPORT_KWH", 0)
    if imp <= 0 or exp <= 0:
        return None
    solar_guess = z.env_float("YEAR_SOLAR_KWH", z.env_float("KWP", 0) * 875) or exp * 1.6
    use_day, solar = fit_year(imp, exp, solar_guess)
    after = date(2027, 6, 1)
    dynamic = z.is_dynamic_on(after)
    tr = replace(z.tariff_from_env(after), net_metering=False)
    tr_nm = replace(tr, net_metering=True)
    loss = 0.0
    res = {b.key: {"battery": b, "saving": 0.0} for b in catalogue()}
    for m in range(1, 13):
        u, prices = typical_month(m, use_day, solar), month_prices(m, tr, dynamic)
        scale = month_days(m) / 4
        loss += sum(v[1] * (tr_nm.solar_value(prices[h]) - tr.solar_value(prices[h]))
                    for h, v in u.items()) * scale
        for b in res.values():
            b["saving"] += simulate(u, prices, tr, b["battery"])["saving"] * scale
    for r in res.values():
        r["payback"] = r["battery"].price / r["saving"] if r["saving"] > 0 else None
        r["pays_off"] = r["payback"] is not None and r["payback"] <= r["battery"].life_years
    return {"loss": loss, "results": list(res.values())}


def build_report(check: dict | None) -> str:
    lines = [t("title")]
    if not check:
        return "\n".join(lines + [t("missing")])
    lines += [t("loss", eur=check["loss"]), t("shift"), t("header")]
    for r in check["results"]:
        b = r["battery"]
        pb = t("pb", y=r["payback"]) if r["payback"] else t("nopb")
        lines.append(t("row", name=b.name, price=b.price, save=max(r["saving"], 0), pb=pb))
    ok = [r for r in check["results"] if r["pays_off"]]
    if ok:
        top = min(ok, key=lambda r: r["payback"])
        lines.append(t("best", name=top["battery"].name, y=top["payback"], life=top["battery"].life_years))
    else:
        lines.append(t("none"))
    lines.append(t("foot", d=PRICES_CHECKED))
    return "\n".join(lines)
