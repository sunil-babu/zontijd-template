#!/usr/bin/env python3
"""ZonTijd contract check: dynamic or fixed, on your own usage, under 2027 rules (no net metering).

Uses the same yearly bill numbers as the battery check (YEAR_IMPORT_KWH, YEAR_EXPORT_KWH) and a
typical year fitted to them. Compares:
  - your current contract (CONTRACT, with FIXED_PRICE or TOU_RATES and your supplier's feed-in terms)
  - a dynamic contract in a calm and an expensive market year
  - a dynamic contract when you follow ZonTijd's tips (part of the evening use moved to cheap/sunny hours)
If you are already on dynamic, it compares against a typical fixed offer (COMPARE_FIXED_PRICE,
COMPARE_EXPORT_PRICE). Monthly fixed fees are left out: compare those yourself.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import date

import battery as b
import zontijd as z

DYN_MARKUP = 0.016      # typical dynamic markup per kWh excl. VAT (Nov 2026)
DYN_FEEDIN = 0.0        # typical: market price for exported kWh, no costs or bonus

TEXT = {
    "title": {"nl": "📑 ZonTijd contract-check (2027, zonder salderen)",
              "en": "📑 ZonTijd contract check (2027, no net metering)"},
    "current": {"nl": "Je huidige contract ({kind}): ~€{eur:.0f} per jaar", "en": "Your current contract ({kind}): ~€{eur:.0f} a year"},
    "fixed": {"nl": "Een vast contract (€{p:.2f}/kWh): ~€{eur:.0f} per jaar", "en": "A fixed contract (€{p:.2f}/kWh): ~€{eur:.0f} a year"},
    "dyn": {"nl": "Dynamisch: ~€{eur:.0f} per jaar (in een duur jaar ~€{hi:.0f})",
            "en": "Dynamic: ~€{eur:.0f} a year (in an expensive year ~€{hi:.0f})"},
    "dyn_tips": {"nl": "Dynamisch + ZonTijd-tips volgen: ~€{eur:.0f} per jaar", "en": "Dynamic + following ZonTijd's tips: ~€{eur:.0f} a year"},
    "go_dyn": {"nl": "👉 Dynamisch loont waarschijnlijk: ~€{eur:.0f} per jaar goedkoper als je de tips volgt.",
               "en": "👉 Dynamic probably pays: ~€{eur:.0f} a year cheaper if you follow the tips."},
    "stay_dyn": {"nl": "👉 Dynamisch blijft voor jou de goedkoopste keuze (~€{eur:.0f} per jaar t.o.v. vast).",
                 "en": "👉 Dynamic stays your cheapest option (~€{eur:.0f} a year vs fixed)."},
    "go_fixed": {"nl": "👉 Vast is voor jou waarschijnlijk goedkoper of even duur, en geeft zekerheid.",
                 "en": "👉 Fixed is probably cheaper or about the same for you, and gives certainty."},
    "close": {"nl": "👉 Het verschil is klein (minder dan €50 per jaar). Vast geeft zekerheid, dynamisch beloont slim verbruik.",
              "en": "👉 The difference is small (under €50 a year). Fixed gives certainty, dynamic rewards smart use."},
    "foot": {"nl": "Schatting met een gemiddeld zonjaar en typische prijzen; vaste kosten per maand niet meegerekend.",
             "en": "Estimate with an average solar year and typical prices; monthly fixed fees not included."},
}
KIND = {"nl": {"fixed": "vast", "tou": "dal/piek", "dynamic": "dynamisch"},
        "en": {"fixed": "fixed", "tou": "day/night", "dynamic": "dynamic"}}


def t(key: str, **kw) -> str:
    return TEXT[key][z.lang()].format(**kw)


def shifted_shape(share: float) -> list[float]:
    """Move `share` of the 17:00-22:00 use to 11:00-15:00 (laundry, dishwasher, car in daytime)."""
    shape = list(b.USE_SHAPE)
    moved = sum(shape[h] * share for h in range(17, 22))
    for h in range(17, 22):
        shape[h] *= 1 - share
    for h in range(11, 15):
        shape[h] += moved / 4
    return shape


def year_cost(use_day: float, solar: float, tariff: z.Tariff, dynamic: bool, shape=None, market_factor=1.0) -> float:
    total = 0.0
    for m in range(1, 13):
        u = b.typical_month(m, use_day, solar, shape)
        prices = b.month_prices(m, tariff, dynamic)
        if dynamic:
            prices = {h: p * market_factor for h, p in prices.items()}
        total += sum(v[0] * tariff.import_price(prices[h]) - v[1] * tariff.solar_value(prices[h])
                     for h, v in u.items()) * b.month_days(m) / 4
    return total


def check() -> dict | None:
    imp, exp = z.env_float("YEAR_IMPORT_KWH", 0), z.env_float("YEAR_EXPORT_KWH", 0)
    if imp <= 0:
        return None
    exp = max(exp, 0.0)
    solar_guess = z.env_float("YEAR_SOLAR_KWH", z.env_float("KWP", 0) * 875) or exp * 1.6
    use_day, solar = b.fit_year(imp, exp, solar_guess) if exp > 0 else (imp / 365, 0.0)
    after = date(2027, 6, 1)
    base = replace(z.tariff_from_env(after), net_metering=False)
    entry = z.SUPPLIERS.get(z.env_str("SUPPLIER").lower().replace(" ", ""))
    dyn = replace(base, export_price=None,
                  markup=z.env_float("SUPPLIER_MARKUP", entry[1] if entry and entry[1] is not None else DYN_MARKUP),
                  feedin_adj=z.env_float("FEEDIN_ADJ", entry[2] if entry and entry[2] is not None else DYN_FEEDIN))
    shape = shifted_shape(z.env_float("SHIFT_SHARE", 0.25))
    out = {"kind": z.contract(),
           "dyn": year_cost(use_day, solar, dyn, True),
           "dyn_hi": year_cost(use_day, solar, dyn, True, market_factor=1.5),
           "dyn_tips": year_cost(use_day, solar, dyn, True, shape)}
    if z.contract() == "dynamic":
        p = z.env_float("COMPARE_FIXED_PRICE", 0.26)
        fixed = replace(base, export_price=z.env_float("COMPARE_EXPORT_PRICE", 0.03))
        saved = dict(z.SETTINGS)
        z.SETTINGS.update({"CONTRACT": "fixed", "FIXED_PRICE": str(p)})
        try:
            out["fixed"] = year_cost(use_day, solar, fixed, False)
        finally:
            z.SETTINGS.clear()
            z.SETTINGS.update(saved)
        out["fixed_price"] = p
    else:
        out["current"] = year_cost(use_day, solar, base, False)
    return out


def build_report(c: dict | None) -> str:
    lines = [t("title")]
    if not c:
        return "\n".join(lines + [b.t("missing")])
    if "current" in c:
        lines.append(t("current", kind=KIND[z.lang()][c["kind"]], eur=c["current"]))
        ref = c["current"]
    else:
        lines.append(t("fixed", p=c["fixed_price"], eur=c["fixed"]))
        ref = c["fixed"]
    lines += [t("dyn", eur=c["dyn"], hi=c["dyn_hi"]), t("dyn_tips", eur=c["dyn_tips"])]
    gain = ref - c["dyn_tips"]
    if abs(gain) < 50:
        lines.append(t("close"))
    elif gain > 0:
        lines.append(t("stay_dyn" if c["kind"] == "dynamic" else "go_dyn", eur=gain))
    else:
        lines.append(t("go_fixed"))
    lines.append(t("foot"))
    return "\n".join(lines)
