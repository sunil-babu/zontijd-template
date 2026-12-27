#!/usr/bin/env python3
"""ZonTijd: one daily message with the cheapest times to run your appliances tomorrow.

Uses only the Python standard library. All settings come from environment variables
(GitHub Actions variables and secrets); see README.md for the full list.

Data sources (free, no API key):
  - Dutch day-ahead prices: EnergyZero, with Frank Energie as fallback
  - Solar forecast: Forecast.Solar public API (optional)
  - Weather: Open-Meteo (optional)
Notifications: ntfy (phone app), email (mail.py) and/or a Telegram bot. Each household picks
ALERTS = ntfy, email or both.
"""

from __future__ import annotations

import functools
import glob
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

try:
    TZ = ZoneInfo("Europe/Amsterdam")
except Exception:  # e.g. a system without tzdata: fall back to the local time zone
    TZ = datetime.now().astimezone().tzinfo
UA = {"User-Agent": "zontijd-template/1.0"}


# ---------------------------------------------------------------- settings

# Settings for the household being processed right now: the repo owner's environment,
# or one friend's file from friends/ (see run_friends).
SETTINGS: dict[str, str] = {}


def load_all_vars() -> dict[str, str]:
    """GitHub Actions passes every repository variable as one JSON blob (ALL_VARS), so new
    settings work without editing the workflow. Real environment variables win."""
    out: dict[str, str] = {}
    try:
        out.update({k: str(v) for k, v in json.loads(os.environ.get("ALL_VARS") or "{}").items()})
    except ValueError:
        print("ALL_VARS is not valid JSON; ignoring it", file=sys.stderr)
    out.update(os.environ)
    out.pop("ALL_VARS", None)
    return out


def env_float(name: str, default: float) -> float:
    raw = str(SETTINGS.get(name, "")).strip().replace(",", ".")
    return float(raw) if raw else default


def env_str(name: str, default: str = "") -> str:
    return str(SETTINGS.get(name, "")).strip() or default


def lang() -> str:
    return "en" if env_str("LANGUAGE", "nl").lower().startswith("en") else "nl"


# ---------------------------------------------------------------- texts (NL / EN)

TEXT = {
    "title": {"nl": "⚡ ZonTijd voor {day}", "en": "⚡ ZonTijd for {day}"},
    "no_prices": {"nl": "De prijzen voor morgen zijn nog niet bekend.",
                  "en": "Prices for tomorrow aren't published yet."},
    "tomorrow": {"nl": "Morgen", "en": "Tomorrow"},
    "sun_h": {"nl": "u zon", "en": "h sun"},
    "rain": {"nl": "mm regen", "en": "mm rain"},
    "solar": {"nl": "🔆 Verwachte zonnestroom: ongeveer {kwh:.0f} kWh",
              "en": "🔆 Expected solar: about {kwh:.0f} kWh"},
    "ev_sun": {"nl": "🚗☀️ Zonnig genoeg om de auto rond het middaguur op eigen zonnestroom te laden",
               "en": "🚗☀️ Sunny enough to charge the car on your own solar around midday"},
    "ev_night": {"nl": "🚗🌙 Weinig zon, laad de auto dus 's nachts",
                 "en": "🚗🌙 Little sun, so charge the car at night"},
    "solar_share": {"nl": "{p:.0%} zon", "en": "{p:.0%} solar"},
    "saves": {"nl": "bespaart ~€{eur:.2f} t.o.v. duurste moment", "en": "saves ~€{eur:.2f} vs worst time"},
    "switch": {"nl": "(Vast tarief tot {d}, daarna dynamische prijzen)",
               "en": "(Fixed rates until {d}, dynamic prices after that)"},
    "avoid": {"nl": "🚫 Liever niet: ", "en": "🚫 Avoid: "},
    "range": {"nl": "Goedkoopste uur {h}:00 voor €{lo:.2f}/kWh, duurste €{hi:.2f}/kWh (schatting all-in)",
              "en": "Cheapest hour {h}:00 at €{lo:.2f}/kWh, priciest €{hi:.2f}/kWh (all-in estimate)"},
    "negative": {"nl": "💸 Negatieve prijzen {a}:00–{b}:00. Gebruik dan stroom!",
                 "en": "💸 Negative market prices {a}:00–{b}:00. Use power then!"},
    "flat_nosun": {"nl": "Je stroomprijs is de hele dag gelijk en er is geen zonneprognose, dus het tijdstip maakt niet uit.",
                   "en": "Your price is the same all day and there is no solar forecast, so timing doesn't matter."},
    "flat": {"nl": "Je stroomprijs is de hele dag gelijk, dus de tijden hierboven volgen de zon.",
             "en": "Your price is the same all day, so the times above follow the sun."},
}

DAYS = {"nl": ["maandag", "dinsdag", "woensdag", "donderdag", "vrijdag", "zaterdag", "zondag"],
        "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]}
MONTHS = {"nl": ["jan", "feb", "mrt", "apr", "mei", "jun", "jul", "aug", "sep", "okt", "nov", "dec"],
          "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]}


def t(key: str, **kw) -> str:
    return TEXT[key][lang()].format(**kw)


def localize(text: str) -> str:
    """Dutch writes decimals with a comma: €0,19 and 3,5 u zon."""
    return re.sub(r"(?<=\d)\.(?=\d)", ",", text) if lang() == "nl" else text


def fmt_day(d: date) -> str:
    return f"{DAYS[lang()][d.weekday()]} {d.day} {MONTHS[lang()][d.month - 1]}"


# ---------------------------------------------------------------- appliances

@dataclass
class Appliance:
    key: str
    name: str
    emoji: str
    hours: int          # how long it runs
    kwh: float          # energy per run
    earliest: int       # earliest start hour (local)
    latest_end: int     # must be finished by this hour (local, 24 = midnight)

    @property
    def kw(self) -> float:
        return self.kwh / self.hours


# key: (NL name, EN name, emoji, hours, kWh, needs someone at home to start it)
KNOWN_APPLIANCES = {
    "washer": ("Wasmachine", "Washer", "👕", 2, 1.0, True),
    "dryer": ("Droger", "Dryer", "🌀", 2, 2.5, True),
    "dishwasher": ("Vaatwasser", "Dishwasher", "🍽️", 2, 1.2, False),
    "ev": ("Auto laden", "EV charging", "🚗", 4, 30.0, False),
    "boiler": ("Boiler", "Water heater", "🚿", 2, 3.0, False),
}


def appliances_from_env() -> list[Appliance]:
    """APPLIANCES is a comma list, e.g. "washer,dryer,ev". Each can be tuned with
    <KEY>_HOURS, <KEY>_KWH, <KEY>_FROM and <KEY>_UNTIL (e.g. EV_KWH=20)."""
    keys = [k.strip().lower() for k in env_str("APPLIANCES", "washer,dryer,dishwasher").split(",") if k.strip()]
    hands_from, hands_until = int(env_float("HANDS_ON_FROM", 7)), int(env_float("HANDS_ON_UNTIL", 23))
    out = []
    for key in keys:
        if key not in KNOWN_APPLIANCES:
            print(f"Unknown appliance '{key}' (known: {', '.join(KNOWN_APPLIANCES)})", file=sys.stderr)
            continue
        nl, en, emoji, hours, kwh, hands_on = KNOWN_APPLIANCES[key]
        p = key.upper()
        out.append(Appliance(
            key, nl if lang() == "nl" else en, emoji,
            int(env_float(f"{p}_HOURS", hours)), env_float(f"{p}_KWH", kwh),
            int(env_float(f"{p}_FROM", hands_from if hands_on else 0)),
            int(env_float(f"{p}_UNTIL", hands_until if hands_on else 24)),
        ))
    return out


# ---------------------------------------------------------------- data fetching

def http_json(url: str, body: dict | None = None) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    headers = {**UA, "Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as exc:
        detail = exc.read()[:300].decode("utf-8", "replace")
        raise RuntimeError(f"HTTP {exc.code} from {url.split('?')[0]}: {detail}") from exc


def fetch_energyzero(start: datetime, end: datetime) -> dict[datetime, float]:
    q = urllib.parse.urlencode({
        "fromDate": start.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        "toDate": end.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.999Z"),
        "tillDate": end.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.999Z"),
        "interval": 4,      # hourly
        "usageType": 1,     # electricity
        "inclBtw": "false",
    })
    data = http_json(f"https://api.energyzero.nl/v1/energyprices?{q}")
    return to_hourly(data.get("Prices", []))


def fetch_frank(start: datetime, end: datetime) -> dict[datetime, float]:
    """Frank Energie's public GraphQL API (no key). marketPrice is EUR/kWh excl. VAT and tax.
    Frank has changed the query arguments before, so two known forms are tried."""
    day_after = (end + timedelta(seconds=1)).date()
    queries = [
        f'query {{ marketPrices(startDate: "{start.date().isoformat()}", endDate: "{day_after.isoformat()}") '
        "{ electricityPrices { from till marketPrice } } }",
        f'query {{ marketPrices(date: "{start.date().isoformat()}") {{ electricityPrices {{ from till marketPrice }} }} }}',
    ]
    errors = []
    for query in queries:
        data = http_json("https://graphql.frankenergie.nl/", {"query": query})
        if not data.get("errors"):
            rows = data["data"]["marketPrices"]["electricityPrices"]
            return to_hourly([{"readingDate": r["from"], "price": r["marketPrice"]} for r in rows])
        errors.append(data["errors"])
    raise RuntimeError(f"Frank Energie API error: {errors}")


def fetch_energy_charts(start: datetime, end: datetime) -> dict[datetime, float]:
    """Fraunhofer ISE Energy-Charts (free, no key): Dutch day-ahead price in EUR/MWh."""
    q = urllib.parse.urlencode({"bzn": "NL", "start": start.date().isoformat(),
                                "end": (end + timedelta(seconds=1)).date().isoformat()})
    data = http_json(f"https://api.energy-charts.info/price?{q}")
    rows = [{"readingDate": datetime.fromtimestamp(ts, timezone.utc).isoformat(), "price": p / 1000}
            for ts, p in zip(data.get("unix_seconds", []), data.get("price", [])) if p is not None]
    return to_hourly(rows)


@functools.lru_cache(maxsize=4)
def fetch_dynamic_prices(start: datetime, end: datetime) -> dict[datetime, float]:
    """Hourly market price in EUR/kWh, excl. VAT and energy tax, keyed by local hour start."""
    for name, fn in (("EnergyZero", fetch_energyzero), ("Frank Energie", fetch_frank),
                     ("Energy-Charts", fetch_energy_charts)):
        try:
            prices = fn(start, end)
        except Exception as exc:
            print(f"Price source {name} failed: {exc}", file=sys.stderr)
            continue
        if prices:
            print(f"Prices from {name}: {len(prices)} hours", file=sys.stderr)
            return prices
        print(f"Price source {name} returned no prices", file=sys.stderr)
    return {}


def to_hourly(rows: list[dict]) -> dict[datetime, float]:
    """Average any sub-hourly (e.g. 15-minute) prices into local clock hours."""
    buckets: dict[datetime, list[float]] = {}
    for row in rows:
        ts = datetime.fromisoformat(row["readingDate"].replace("Z", "+00:00")).astimezone(TZ)
        hour = ts.replace(minute=0, second=0, microsecond=0)
        buckets.setdefault(hour, []).append(float(row["price"]))
    return {h: sum(v) / len(v) for h, v in sorted(buckets.items())}


# ---------------------------------------------------------------- contract types
#
# CONTRACT = dynamic  -> hourly day-ahead prices (default)
# CONTRACT = fixed    -> one price all day (FIXED_PRICE, incl. VAT); only the sun matters
# CONTRACT = dayNight -> time-of-use bands in TOU_RATES, e.g. "23-7=0.21,*=0.27" (incl. VAT)
# DYNAMIC_FROM = YYYY-MM-DD switches a fixed/dayNight contract to dynamic on that date.

def contract() -> str:
    c = env_str("CONTRACT", "dynamic").lower().replace("-", "").replace("_", "")
    return {"daynight": "tou", "tou": "tou", "fixed": "fixed", "vast": "fixed"}.get(c, "dynamic")


def dynamic_from() -> date | None:
    if contract() == "dynamic":
        return None
    raw = env_str("DYNAMIC_FROM")
    return date.fromisoformat(raw) if raw else None


def rate_table() -> tuple[dict[int, float], float]:
    """All-in rate per local hour (incl. VAT) for fixed and day/night contracts."""
    if contract() == "fixed":
        return {}, env_float("FIXED_PRICE", 0.27)
    table: dict[int, float] = {}
    default = 0.27
    for part in env_str("TOU_RATES", "23-7=0.21,*=0.27").split(","):
        hours, price = part.split("=")
        price_f = float(price.replace(";", "."))
        if hours.strip() == "*":
            default = price_f
            continue
        a, b = (int(x) for x in hours.split("-"))
        span = range(a, b) if a < b else list(range(a, 24)) + list(range(0, b))   # 23-7 wraps midnight
        for h in span:
            table[h] = price_f
    return table, default


def contract_prices(start: datetime, end: datetime, tariff: "Tariff") -> dict[datetime, float]:
    """Fixed or day/night rates, expressed as an equivalent market price so the cost maths stays the same."""
    table, default = rate_table()
    out: dict[datetime, float] = {}
    h = start.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0)
    while h <= end:   # step in UTC so 23- and 25-hour days (clock change) come out right
        local = h.astimezone(TZ)
        out[local] = table.get(local.hour, default) / (1 + tariff.vat) - tariff.markup - tariff.energy_tax
        h += timedelta(hours=1)
    return out


def fetch_market_prices(start: datetime, end: datetime, tariff: "Tariff") -> dict[datetime, float]:
    if contract() == "dynamic":
        return fetch_dynamic_prices(start, end)
    switch = dynamic_from()
    prices = contract_prices(start, end, tariff)
    if switch and end.astimezone(TZ).date() >= switch:
        prices = {h: p for h, p in prices.items() if h.date() < switch}
        prices.update({h: p for h, p in fetch_dynamic_prices(start, end).items() if h.date() >= switch})
    return dict(sorted(prices.items()))


def is_dynamic_on(day: date) -> bool:
    if contract() == "dynamic":
        return True
    switch = dynamic_from()
    return bool(switch and day >= switch)


# ---------------------------------------------------------------- solar

def fetch_solar_kw(lat: float, lon: float, tilt: float, azimuth: float, kwp: float) -> dict[datetime, float]:
    """Expected average solar output (kW) per local hour. Fetched once per area for 1 kWp and scaled,
    so many households share one request: location rounded to 0.1° (about 10 km), roof angle to 5°
    and direction to 10°. That is well inside the accuracy of a day-ahead forecast."""
    per_kwp = solar_per_kwp(round(lat, 1), round(lon, 1), int(5 * round(tilt / 5)), int(10 * round(azimuth / 10)))
    return {h: kw * kwp for h, kw in per_kwp.items()}


@functools.lru_cache(maxsize=256)
def solar_per_kwp(lat: float, lon: float, tilt: int, azimuth: int) -> dict[datetime, float]:
    """kW per kWp per local hour: Forecast.Solar first; its free plan allows only about 12 requests
    an hour, so when it says no (or is down) Open-Meteo's sunlight on the tilted panel takes over."""
    try:
        url = f"https://api.forecast.solar/estimate/watthours/period/{lat}/{lon}/{tilt}/{azimuth}/1"
        out = solar_from_period(http_json(url).get("result", {}))
        if out:
            return out
    except Exception as exc:
        print(f"Forecast.Solar unavailable ({exc}); using Open-Meteo", file=sys.stderr)
    return solar_open_meteo(lat, lon, tilt, azimuth)


PERFORMANCE_RATIO = 0.85    # inverter, cables, heat and dirt: a usual figure for a home system


def solar_open_meteo(lat: float, lon: float, tilt: int, azimuth: int) -> dict[datetime, float]:
    """Open-Meteo's forecast of sunlight on a tilted panel (W/m², same azimuth convention: 0 = south,
    -90 = east, 90 = west). 1000 W/m² on 1 kWp of panels gives about 1 kW before losses."""
    q = urllib.parse.urlencode({"latitude": lat, "longitude": lon, "timezone": "Europe/Amsterdam",
                                "forecast_days": 3, "hourly": "global_tilted_irradiance",
                                "tilt": tilt, "azimuth": azimuth})
    h = http_json(f"https://api.open-meteo.com/v1/forecast?{q}")["hourly"]
    return solar_from_irradiance(h["time"], h["global_tilted_irradiance"])


def solar_from_irradiance(times: list[str], wm2: list[float | None]) -> dict[datetime, float]:
    """Open-Meteo's hourly sunlight is the average over the hour BEFORE each time stamp."""
    out: dict[datetime, float] = {}
    for stamp, w in zip(times, wm2):
        if w is None:
            continue
        hour = datetime.strptime(stamp, "%Y-%m-%dT%H:%M").replace(tzinfo=TZ) - timedelta(hours=1)
        out[hour] = max(0.0, float(w)) / 1000.0 * PERFORMANCE_RATIO
    return out


def solar_from_period(result: dict[str, float]) -> dict[datetime, float]:
    """Forecast.Solar 'watthours/period' gives Wh produced in the period ending at each timestamp."""
    out: dict[datetime, float] = {}
    for stamp, wh in result.items():
        end = datetime.strptime(stamp, "%Y-%m-%d %H:%M:%S").replace(tzinfo=TZ)
        hour = (end - timedelta(seconds=1)).replace(minute=0, second=0, microsecond=0)
        out[hour] = out.get(hour, 0.0) + float(wh) / 1000.0
    return out


# ---------------------------------------------------------------- suppliers
#
# Approximate fees per kWh, excl. VAT, as published around Nov 2026. Suppliers change
# these often: SUPPLIER_MARKUP, FEEDIN_ADJ and EXPORT_PRICE override them.
#   markup     - added to the market price for every kWh you buy (dynamic contracts)
#   feedin     - added to the market price for every kWh you export after net metering
#                ends on 1 Jan 2027 (negative = feed-in costs, positive = bonus)
#   export     - net amount per exported kWh on a fixed contract from 2027
#                (feed-in fee minus feed-in costs)
SUPPLIERS = {
    #               name             markup   feedin   export
    "anwb":        ("ANWB Energie",   0.0149,  0.0,     None),
    "budget":      ("Budget Energie", None,    0.0,     0.025),
    "coolblue":    ("Coolblue Energie", None,  0.0,     None),
    "easyenergy":  ("easyEnergy",     0.018,   0.0,     None),
    "eneco":       ("Eneco",          None,    None,    0.0468),
    "energiedirect": ("Energiedirect", 0.0169, -0.0169, None),
    "essent":      ("Essent",         None,    None,    0.0308),
    "frank":       ("Frank Energie",  0.0150,  0.0150,  None),
    "greenchoice": ("Greenchoice",    None,    None,    0.0025),
    "nextenergy":  ("NextEnergy",     0.0174, -0.0174,  None),
    "pure":        ("Pure Energie",   None,    None,    0.0025),
    "tibber":      ("Tibber",         0.0149, -0.0149,  None),
    "vandebron":   ("Vandebron",      None,   -0.0136,  0.0025),
    "vattenfall":  ("Vattenfall",     None,    None,    0.0408),
    "zonneplan":   ("Zonneplan",      0.0165,  0.0165,  None),
}


def supplier_value(field: int, default: float) -> float:
    entry = SUPPLIERS.get(env_str("SUPPLIER").lower().replace(" ", ""))
    value = entry[field] if entry else None
    return default if value is None else value


def energy_tax_for(day: date) -> float:
    """Energiebelasting on electricity per kWh, excl. VAT (2026: 0.1108 and 2027: 0.1065 incl. VAT)."""
    return 0.0880 if day.year >= 2027 else 0.0916


# ---------------------------------------------------------------- pricing model

@dataclass
class Tariff:
    markup: float          # supplier markup per kWh, excl. VAT
    energy_tax: float      # energiebelasting per kWh, excl. VAT
    vat: float             # 0.21
    net_metering: bool     # salderingsregeling (ends 1 Jan 2027)
    feedin_adj: float = 0.0          # dynamic: added to market price per exported kWh
    export_price: float | None = None   # fixed contracts: net amount per exported kWh

    def import_price(self, market: float) -> float:
        return (market + self.markup + self.energy_tax) * (1 + self.vat)

    def solar_value(self, market: float) -> float:
        """What a kWh of your own solar is 'worth' if you export it instead of using it."""
        if self.net_metering:
            return self.import_price(market)   # netted 1:1, so using it or exporting is the same
        if self.export_price is not None:
            return self.export_price
        return market + self.feedin_adj


def tariff_from_env(today: date) -> Tariff:
    nm_raw = env_str("NET_METERING", "auto").lower()
    net_metering = today < date(2027, 1, 1) if nm_raw == "auto" else nm_raw in ("1", "true", "yes", "ja")
    return Tariff(
        markup=env_float("SUPPLIER_MARKUP", supplier_value(1, 0.02)),
        energy_tax=env_float("ENERGY_TAX", energy_tax_for(today)),
        vat=env_float("VAT", 0.21),
        net_metering=net_metering,
        feedin_adj=env_float("FEEDIN_ADJ", supplier_value(2, 0.0)),
        export_price=(None if is_dynamic_on(today) and not env_str("EXPORT_PRICE")
                      else env_float("EXPORT_PRICE", supplier_value(3, 0.03))),
    )


def hour_cost(kw: float, market: float, solar_kw: float, tariff: Tariff) -> float:
    from_solar = min(kw, solar_kw)
    from_grid = kw - from_solar
    return from_grid * tariff.import_price(market) + from_solar * tariff.solar_value(market)


@dataclass
class Slot:
    start: datetime
    hours: int
    cost: float
    solar_share: float
    worst_cost: float
    avg_cost: float = 0.0


def all_slots(app: Appliance, prices: dict[datetime, float], solar: dict[datetime, float],
              tariff: Tariff) -> list[Slot]:
    hours = sorted(prices)
    options: list[Slot] = []
    for i in range(len(hours) - app.hours + 1):
        window = hours[i:i + app.hours]
        if any(window[k + 1] - window[k] != timedelta(hours=1) for k in range(len(window) - 1)):
            continue
        start = window[0]
        if start.hour < app.earliest or start.hour + app.hours > app.latest_end:
            continue
        cost = sum(hour_cost(app.kw, prices[h], solar.get(h, 0.0), tariff) for h in window)
        sol = sum(min(app.kw, solar.get(h, 0.0)) for h in window)
        options.append(Slot(start, app.hours, cost, sol / app.kwh if app.kwh else 0, 0))
    worst = max((o.cost for o in options), default=0)
    avg = sum(o.cost for o in options) / len(options) if options else 0
    for o in options:
        o.worst_cost = worst
        o.avg_cost = avg
    return options


def best_slot(app: Appliance, prices, solar, tariff) -> Slot | None:
    options = all_slots(app, prices, solar, tariff)
    return min(options, key=lambda s: s.cost) if options else None


def best_pair(first: Appliance, second: Appliance, prices, solar, tariff) -> tuple[Slot, Slot] | None:
    """Best washer + dryer combination, with the dryer starting after the washer finishes."""
    a_opts = all_slots(first, prices, solar, tariff)
    b_opts = all_slots(second, prices, solar, tariff)
    pairs = [(a, b) for a in a_opts for b in b_opts if b.start >= a.start + timedelta(hours=a.hours)]
    return min(pairs, key=lambda ab: ab[0].cost + ab[1].cost) if pairs else None


def expensive_hours(prices: dict[datetime, float], n: int = 3) -> list[datetime]:
    return sorted(sorted(prices, key=prices.get, reverse=True)[:n])


# ---------------------------------------------------------------- weather

WEATHER = [  # WMO weather codes used by Open-Meteo: (codes, emoji, NL, EN)
    ((0,), "☀️", "zonnig", "sunny"), ((1,), "🌤️", "overwegend zonnig", "mostly sunny"),
    ((2,), "⛅", "half bewolkt", "partly cloudy"), ((3,), "☁️", "bewolkt", "cloudy"),
    ((45, 48), "🌫️", "mistig", "foggy"), ((51, 53, 55, 56, 57), "🌦️", "motregen", "drizzle"),
    ((61, 63, 65, 66, 67, 80, 81, 82), "🌧️", "regen", "rain"),
    ((71, 73, 75, 77, 85, 86), "🌨️", "sneeuw", "snow"), ((95, 96, 99), "⛈️", "onweer", "thunderstorms"),
]


def fetch_weather(lat: float, lon: float, day: date) -> dict | None:
    """Tomorrow's weather from Open-Meteo (free, no key), once per area of about 10 km."""
    return weather_for_area(round(lat, 1), round(lon, 1), day)


@functools.lru_cache(maxsize=256)
def weather_for_area(lat: float, lon: float, day: date) -> dict | None:
    q = urllib.parse.urlencode({
        "latitude": lat, "longitude": lon, "timezone": "Europe/Amsterdam", "forecast_days": 3,
        "daily": "weather_code,temperature_2m_max,precipitation_sum,sunshine_duration",
    })
    d = http_json(f"https://api.open-meteo.com/v1/forecast?{q}")["daily"]
    if day.isoformat() not in d["time"]:
        return None
    i = d["time"].index(day.isoformat())
    return {"code": int(d["weather_code"][i]), "temp": d["temperature_2m_max"][i],
            "rain": d["precipitation_sum"][i], "sun_h": (d["sunshine_duration"][i] or 0) / 3600}


def weather_lines(w: dict | None, solar_kwh: float | None, ev_kwh: float | None, net_metering: bool) -> list[str]:
    out = []
    if w:
        emoji, text = next(((e, nl if lang() == "nl" else en) for codes, e, nl, en in WEATHER
                            if w["code"] in codes), ("🌡️", "wisselend" if lang() == "nl" else "mixed"))
        line = f"{emoji} {t('tomorrow')}: {text}, {w['temp']:.0f}°C, {w['sun_h']:.1f} {t('sun_h')}"
        if w["rain"] >= 0.5:
            line += f", {w['rain']:.0f} {t('rain')}"
        out.append(line)
    if solar_kwh is not None:
        out.append(t("solar", kwh=solar_kwh))
        if ev_kwh is not None:
            # With net metering (until 31 Dec 2026) exported solar earns the full rate back,
            # so the cheap night rate still beats charging on solar; the tip only applies after.
            if not net_metering and solar_kwh >= max(6.0, ev_kwh * 0.3):
                out.append(t("ev_sun"))
            elif solar_kwh < 2:
                out.append(t("ev_night"))
    return out


# ---------------------------------------------------------------- message

def fmt_range(start: datetime, hours: int) -> str:
    end = start + timedelta(hours=hours)
    return f"{start:%H:%M}–{end:%H:%M}"


def choose_slots(apps: list[Appliance], prices, solar, tariff) -> dict[str, Slot]:
    chosen: dict[str, Slot] = {}
    by_key = {a.key: a for a in apps}
    if "washer" in by_key and "dryer" in by_key:
        pair = best_pair(by_key["washer"], by_key["dryer"], prices, solar, tariff)
        if pair:
            chosen["washer"], chosen["dryer"] = pair
    for app in apps:
        slot = chosen.get(app.key) or best_slot(app, prices, solar, tariff)
        if slot:
            chosen[app.key] = slot
    return chosen


def possible_saving(apps, prices, solar, tariff) -> float:
    """What following today's tips saves compared with running everything at a random time."""
    return sum(max(0.0, s.avg_cost - s.cost) for s in choose_slots(apps, prices, solar, tariff).values())


# ---------------------------------------------------------------- savings log (kept between runs by the workflow cache)

DATA_DIR = "data"


def log_path(label: str) -> str:
    safe = "".join(ch for ch in label.lower() if ch.isalnum() or ch in "-_") or "you"
    return os.path.join(DATA_DIR, f"savings-{safe}.csv")


def log_saving(label: str, day: date, eur: float, tips: int) -> None:
    path = log_path(label)
    rows = {r[0]: r for r in read_log(label)}
    rows[day.isoformat()] = (day.isoformat(), f"{eur:.2f}", str(tips))
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("".join(",".join(r) + "\n" for _, r in sorted(rows.items())))


def read_log(label: str) -> list[tuple[str, str, str]]:
    try:
        with open(log_path(label), encoding="utf-8") as fh:
            return [tuple(line.strip().split(",")) for line in fh if line.count(",") == 2]
    except OSError:
        return []


def month_summary(label: str, year: int, month: int) -> str | None:
    rows = [r for r in read_log(label) if r[0].startswith(f"{year:04d}-{month:02d}")]
    if not rows:
        return None
    total = sum(float(r[1]) for r in rows)
    best = max(rows, key=lambda r: float(r[1]))
    name = MONTHS[lang()][month - 1]
    best_day = fmt_day(date.fromisoformat(best[0]))
    if lang() == "nl":
        return (f"📅 ZonTijd in {name}: met alle tips samen had je ongeveer €{total:.2f} kunnen besparen "
                f"({len(rows)} dagen, beste dag {best_day}: €{float(best[1]):.2f}). "
                "Vergeleken met de apparaten op een willekeurig moment aanzetten.")
    return (f"📅 ZonTijd in {name}: following every tip could have saved you about €{total:.2f} "
            f"({len(rows)} days, best day {best_day}: €{float(best[1]):.2f}), "
            "compared with running your appliances at a random time.")


def build_message(day: date, apps: list[Appliance], prices: dict[datetime, float],
                  solar: dict[datetime, float], tariff: Tariff, weather: dict | None = None) -> str:
    lines = [t("title", day=fmt_day(day))]
    if not prices:
        return lines[0] + "\n" + t("no_prices")
    day_solar = sum(kw for h, kw in solar.items() if h.date() == day) if solar else None
    ev = next((a for a in apps if a.key == "ev"), None)
    lines += weather_lines(weather, day_solar, ev.kwh if ev else None, tariff.net_metering)

    flat = max(prices.values()) - min(prices.values()) < 0.001
    if flat and not day_solar:   # same price all day and no sun: no time is better than another
        lines.append(t("flat_nosun"))
        return "\n".join(lines)

    chosen = choose_slots(apps, prices, solar, tariff)
    for app in apps:
        slot = chosen.get(app.key)
        if not slot:
            continue
        extra = []
        if slot.solar_share >= 0.25:
            extra.append(t("solar_share", p=slot.solar_share))
        saving = slot.worst_cost - slot.cost
        if saving >= 0.05:
            extra.append(t("saves", eur=saving))
        tail = f" ({', '.join(extra)})" if extra else ""
        lines.append(f"{app.emoji} {app.name}: {fmt_range(slot.start, slot.hours)}{tail}")

    switch = dynamic_from()
    if switch and day < switch:
        lines.append(t("switch", d=fmt_day(switch)))

    if flat:
        lines.append(t("flat"))
        return "\n".join(lines)

    peaks = expensive_hours(prices)
    if is_dynamic_on(day):   # with fixed bands every peak hour costs the same, so this adds nothing
        lines.append(t("avoid") + ", ".join(f"{h:%H}:00" for h in peaks))
    cheapest = min(prices, key=prices.get)
    lines.append(t("range", h=f"{cheapest:%H}", lo=tariff.import_price(prices[cheapest]),
                   hi=tariff.import_price(prices[peaks[0]])))
    if is_dynamic_on(day) and any(p < 0 for p in prices.values()):
        neg = [h for h in sorted(prices) if prices[h] < 0]
        lines.append(t("negative", a=f"{neg[0]:%H}", b=f"{neg[-1] + timedelta(hours=1):%H}"))
    return "\n".join(lines)


# ---------------------------------------------------------------- notify

def send_ntfy(topic: str, text: str, server: str = "https://ntfy.sh", title: str = "ZonTijd") -> None:
    req = urllib.request.Request(
        f"{server.rstrip('/')}/{urllib.parse.quote(topic)}",
        data=text.encode("utf-8"),
        headers={**UA, "Title": title.encode("ascii", "ignore").decode() or "ZonTijd", "Tags": "zap"},
        method="POST",
    )
    urllib.request.urlopen(req, timeout=30).read()


def send_telegram(token: str, chat_id: str, text: str) -> None:
    body = urllib.parse.urlencode({"chat_id": chat_id, "text": text}).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage", data=body, headers=UA)
    urllib.request.urlopen(req, timeout=30).read()


def notify(text: str, title: str = "ZonTijd") -> bool:
    """Send one message the way this household chose: ntfy, email or both (mail.py), and Telegram."""
    import mail
    sent = mail.deliver(title, text, lambda: send_ntfy(env_str("NTFY_TOPIC"), text, env_str("NTFY_SERVER", "https://ntfy.sh"),
                                                       title), env_str)
    if env_str("TELEGRAM_BOT_TOKEN") and env_str("TELEGRAM_CHAT_ID"):
        send_telegram(env_str("TELEGRAM_BOT_TOKEN"), env_str("TELEGRAM_CHAT_ID"), text)
        sent = True
    return sent


# ---------------------------------------------------------------- main

def run_household(label: str) -> bool | None:
    """Build and send tomorrow's message for the household in SETTINGS. True if sent, None if
    tomorrow's prices aren't out yet (a later run sends it), False if nothing could be sent."""
    now = datetime.now(TZ)
    day = now.date() + timedelta(days=1)
    start = datetime.combine(day, datetime.min.time(), TZ)
    end = start + timedelta(days=1) - timedelta(seconds=1)
    tariff = tariff_from_env(now.date())

    prices = {h: p for h, p in fetch_market_prices(start, end, tariff).items() if h.date() == day}
    if not prices:
        print(f"[{label}] No prices for tomorrow yet (or all price sources failed).", file=sys.stderr)
        return None

    solar: dict[datetime, float] = {}
    if env_str("LAT") and env_str("LON") and env_str("KWP"):
        try:
            solar = fetch_solar_kw(env_float("LAT", 0), env_float("LON", 0), env_float("TILT", 35),
                                   env_float("AZIMUTH", 0), env_float("KWP", 0))
        except Exception as exc:  # solar is a nice-to-have; prices still work without it
            print(f"Solar forecast unavailable: {exc}", file=sys.stderr)

    weather = None
    if env_str("LAT") and env_str("LON"):
        try:
            weather = fetch_weather(env_float("LAT", 0), env_float("LON", 0), day)
        except Exception as exc:
            print(f"Weather unavailable: {exc}", file=sys.stderr)

    apps = appliances_from_env()
    msg = build_message(day, apps, prices, solar, tariff, weather)
    log_saving(label, day, possible_saving(apps, prices, solar, tariff), len(apps))

    messages = [msg]
    extra = env_str("EXTRA").lower()
    prev = now.date().replace(day=1) - timedelta(days=1)
    if now.date().day == 1 or extra == "savings":
        summary = month_summary(label, prev.year, prev.month)
        if summary:
            messages.append(summary)
    if (now.date().day == 1 and now.month in (1, 4, 7, 10, 12) and env_str("YEAR_IMPORT_KWH")) or extra == "battery":
        import battery
        messages.append(battery.build_report(battery.yearly_check()))
    if (now.date().day == 1 and now.month == 12 and env_str("YEAR_IMPORT_KWH")) or extra == "contract":
        import contract
        messages.append(contract.build_report(contract.check()))
    # Loont het? Upgrades after subsidy: quarterly, plus 10 Dec ahead of the yearly subsidy changes
    if (((now.date().day == 1 and now.month in (1, 4, 7, 10)) or (now.date().day == 10 and now.month == 12))
            and env_str("YEAR_GAS_M3")) or extra == "upgrades":
        import loonhet
        messages.append(loonhet.build_report(loonhet.check()))

    manage = env_str("MANAGE_URL")
    sent = False
    for text in messages:
        text = localize(text)
        if manage:      # people who signed up on the website: where to change, pause or stop
            text += "\n\n" + (f"Instellingen wijzigen of pauzeren: {manage}" if lang() == "nl"
                               else f"Change or pause your settings: {manage}")
        print(f"--- {label}\n{text}")
        sent = notify(text) or sent
    if not sent:
        print(f"[{label}] No notification channel set (NTFY_TOPIC, EMAIL or TELEGRAM_*); printed only.", file=sys.stderr)
    return sent


def load_friends(folder: str = "friends") -> list[tuple[str, dict[str, str]]]:
    """Friends without GitHub: one JSON file per household in friends/, made with the setup form."""
    out = []
    for path in sorted(glob.glob(os.path.join(folder, "*.json"))):
        try:
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
            out.append((os.path.basename(path)[:-5], {k: str(v) for k, v in data.items()}))
        except (OSError, ValueError) as exc:
            print(f"Skipping {path}: {exc}", file=sys.stderr)
    return out


# Which household already got tomorrow's plan, so the backup runs (15:00/17:00 UTC) only send
# what the first run couldn't. Kept in data/ (the Actions cache), never in the repo.
LAST_RUN_UTC_HOUR = 17     # the last scheduled try; still no prices then = a real problem (red run)


def _sent_path() -> str:
    return os.path.join(DATA_DIR, "sent.json")


def plan_sent(label: str, day: date) -> bool:
    try:
        with open(_sent_path(), encoding="utf-8") as fh:
            return json.load(fh).get(label) == day.isoformat()
    except (OSError, ValueError):
        return False


def mark_sent(label: str, day: date) -> None:
    try:
        with open(_sent_path(), encoding="utf-8") as fh:
            done = json.load(fh)
    except (OSError, ValueError):
        done = {}
    done[label] = day.isoformat()
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(_sent_path(), "w", encoding="utf-8") as fh:
        json.dump(done, fh)


def warn_refused(households: int, reasons: list[str], day: date, manual: bool) -> None:
    """Tell the owner that emails were refused, in the ntfy app (an email could be refused too).
    At most twice a day: the first time it happens, and after the last try if it still goes wrong.
    WARN_TOPIC = the owner's ntfy topic; without it their own NTFY_TOPIC, if they have one."""
    topic = (os.environ.get("WARN_TOPIC") or os.environ.get("NTFY_TOPIC") or "").strip()
    last = datetime.now(timezone.utc).hour >= LAST_RUN_UTC_HOUR
    why = ", ".join(sorted(set(reasons)))
    print(f"::error::Emails refused for {households} household(s): {why}")
    if not topic:
        print("No WARN_TOPIC set, so no warning on the phone.", file=sys.stderr)
        return
    if not manual and not last and plan_sent("_warned", day):
        return
    text = f"{households} household(s) did not get their ZonTijd email today. Reason: {why}.\n"
    if any(r.endswith("_429") for r in reasons):
        text += "429 = the mail limit is reached (Resend free: 100 a day). A day limit only opens again during the night.\n"
    text += ("This was the last try today." if last
             else "The next scheduled run tries again. You only hear more if the last try fails too.")
    try:
        send_ntfy(topic, text, os.environ.get("NTFY_SERVER") or "https://ntfy.sh", "ZonTijd: emails refused")
        mark_sent("_warned", day)
    except Exception as exc:        # the red run still shows it
        print(f"Warning not sent: {exc}", file=sys.stderr)


FREE_MANAGE_URL = "https://zontijd.nl/tips/"


def load_signups(owner: dict[str, str]) -> list[tuple[str, dict[str, str]]]:
    """People who signed up themselves on zontijd.nl (free daily tips): read from the ZonTijd Worker
    with the same MAIL_API + MAIL_TOKEN that sends the email. Nothing there, or switched off = none."""
    base, token = owner.get("MAIL_API", "").strip().rstrip("/"), owner.get("MAIL_TOKEN", "").strip()
    if not base or not token or owner.get("FREE_SIGNUPS", "").strip().lower() == "off":
        return []
    out, cursor = [], ""
    for _ in range(50):                       # 500 per page; 50 pages is far beyond the free mail limit
        url = f"{base}/api/free/active" + (f"?cursor={urllib.parse.quote(cursor)}" if cursor else "")
        req = urllib.request.Request(url, headers={**UA, "Authorization": f"Bearer {token}", "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                page = json.load(resp)
        except urllib.error.HTTPError as exc:
            if exc.code != 503:              # 503 = free sign-up not switched on: nothing to do
                print(f"Free sign-ups unavailable: HTTP {exc.code}", file=sys.stderr)
            return out
        except (OSError, ValueError) as exc:
            print(f"Free sign-ups unavailable: {exc}", file=sys.stderr)
            return out
        for u in page.get("users", []):
            cfg = {k: str(v) for k, v in (u.get("cfg") or {}).items()}
            cfg.update({"EMAIL": str(u.get("email", "")), "LANGUAGE": cfg.get("LANGUAGE") or u.get("lang") or "nl",
                        "MANAGE_URL": FREE_MANAGE_URL})
            out.append(("free-" + str(u.get("id", ""))[:12], cfg))
        cursor = page.get("cursor") or ""
        if not cursor:
            break
    if out:
        print(f"Free sign-ups: {len(out)} households", file=sys.stderr)
    return out


def main() -> int:
    global SETTINGS
    import mail
    owner = load_all_vars()
    households: list[tuple[str, dict[str, str]]] = []
    if owner.get("NTFY_TOPIC", "").strip() or owner.get("EMAIL", "").strip() or owner.get("TELEGRAM_BOT_TOKEN", "").strip():
        households.append(("you", owner))
    # How mail is sent is the owner's (their Worker or Resend account); where it goes is each friend's.
    shared = {k: owner[k] for k in ("NTFY_SERVER", "EXTRA", "MAIL_API", "MAIL_TOKEN", "RESEND_KEY", "MAIL_FROM", "MAIL_REPLY")
              if owner.get(k)}
    households += [(name, {**shared, **cfg}) for name, cfg in load_friends()]
    households += [(name, {**shared, **cfg}) for name, cfg in load_signups(owner)]
    sample_only = not households
    if sample_only:
        households.append(("you", owner))   # nothing configured: print a sample message only

    tomorrow = datetime.now(TZ).date() + timedelta(days=1)
    manual = os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch"    # the test button always sends
    failures = waiting = skipped = 0
    refused = 0             # households with an email the mail service did not take
    mail.refused.clear()
    for label, cfg in households:
        if not sample_only and not manual and plan_sent(label, tomorrow):
            skipped += 1
            continue
        SETTINGS = cfg
        before = len(mail.refused)
        try:
            ok = run_household(label)
        except Exception as exc:   # one friend's bad settings must not stop the others
            print(f"[{label}] failed: {exc}", file=sys.stderr)
            ok = False
        refused += len(mail.refused) > before
        if ok is None:
            waiting += 1
        elif ok:
            mark_sent(label, tomorrow)
        else:
            failures += 1
    sent = len(households) - failures - waiting - skipped
    print(f"Done: {sent} sent, {skipped} already sent earlier, {waiting} waiting for prices, {failures} failed.",
          file=sys.stderr)
    if sample_only:
        print("No household set up yet (no NTFY_TOPIC/EMAIL here, no friends/*.json): sample only, nothing to fail.",
              file=sys.stderr)
        return 0
    if refused:
        warn_refused(refused, mail.refused, tomorrow, manual)
    if waiting:
        if datetime.now(timezone.utc).hour >= LAST_RUN_UTC_HOUR:
            print("Still no prices for tomorrow after the last try: every price source failed.", file=sys.stderr)
            return 1
        print("Tomorrow's prices come out around 13:00 Dutch time; the next scheduled run sends the plan.",
              file=sys.stderr)
    if refused:             # red, so a refused email never looks like a good run
        return 1
    return 1 if failures and failures == len(households) - skipped - waiting else 0


if __name__ == "__main__":
    sys.exit(main())
