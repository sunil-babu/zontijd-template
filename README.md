# ZonTijd ⚡☀️

Elke middag één bericht op je telefoon met de goedkoopste tijden om morgen de wasmachine, droger, vaatwasser of auto te laden. ZonTijd kijkt naar de stroomprijzen van morgen, je eigen zonnepanelen en het weer.

Gratis: het draait op GitHub Actions in je eigen (privé) kopie, zonder server en zonder account bij ons.

*English version below.*

```
⚡ ZonTijd voor dinsdag 1 dec
⛅ Morgen: half bewolkt, 7°C, 3.0 u zon
🔆 Verwachte zonnestroom: ongeveer 8 kWh
👕 Wasmachine: 10:00–12:00 (100% zon, bespaart ~€0.19 t.o.v. duurste moment)
🌀 Droger: 12:00–14:00 (100% zon, bespaart ~€0.76 t.o.v. duurste moment)
🚗 Auto laden: 01:00–05:00 (bespaart ~€3.73 t.o.v. duurste moment)
🚫 Liever niet: 17:00, 18:00, 19:00
```

## Installeren (ongeveer 15 minuten)

1. **GitHub-account.** Maak er gratis een aan op [github.com](https://github.com/signup) als je die nog niet hebt.
2. **Eigen kopie.** Klik bovenaan deze pagina op **Use this template → Create a new repository**. Kies een naam (bijvoorbeeld `zontijd`) en zet hem op **Private**.
3. **ntfy-app.** Installeer [ntfy](https://ntfy.sh) op je telefoon (Android of iPhone). Tik op **+** en abonneer je op een eigen, moeilijk te raden onderwerp, zoals `zontijd-jan-8h3k2q`. Iedereen die dit woord kent kan je berichten lezen, dus maak het uniek.
4. **Instellingen invullen.** Gebruik het instellingenformulier (link van degene die je ZonTijd gaf; de bron staat in `docs/setup.html`) of de tabel hieronder. In je kopie: **Settings → Secrets and variables → Actions**.
   - Tab **Secrets** → **New repository secret**: naam `NTFY_TOPIC`, waarde je ntfy-onderwerp.
   - Tab **Variables** → **New repository variable**: voeg de instellingen hieronder toe die je nodig hebt.
5. **Testen.** Ga naar **Actions → ZonTijd daily → Run workflow**. Binnen een minuut krijg je het eerste bericht. Daarna komt het elke dag rond 14:30.

Werkt de test niet? Klik in Actions op de rode run en daarna op "Send tomorrow's plan" om de foutmelding te zien.

## Instellingen

Alles is optioneel, behalve `NTFY_TOPIC` (of Telegram). Getallen mogen met punt of komma.

| Naam | Voorbeeld | Wat het doet |
| --- | --- | --- |
| `LANGUAGE` | `nl` | Taal van het bericht: `nl` of `en` |
| `CONTRACT` | `dynamic` | Je contract: `dynamic` (uurprijzen), `dayNight` (dal/piek) of `fixed` (één vaste prijs) |
| `TOU_RATES` | `23-7=0.21,*=0.27` | Alleen bij `dayNight`: prijs per kWh **incl. btw** per tijdvak; `*` is de rest van de dag |
| `FIXED_PRICE` | `0.27` | Alleen bij `fixed`: je prijs per kWh incl. btw |
| `DYNAMIC_FROM` | `2027-02-01` | Bij `dayNight`/`fixed`: datum waarop je overstapt naar dynamisch. ZonTijd schakelt dan zelf om |
| `SUPPLIER_MARKUP` | `0.02` | Bij dynamisch: inkoopvergoeding van je leverancier per kWh **excl. btw** (staat in je contract) |
| `APPLIANCES` | `washer,dryer,ev` | Welke apparaten: `washer`, `dryer`, `dishwasher`, `ev`, `boiler` |
| `LAT` / `LON` | `52.26` / `4.63` | Locatie (2 decimalen is genoeg). Nodig voor zon en weer |
| `KWP` | `4.3` | Vermogen van je panelen in kWp (aantal panelen × wattpiek ÷ 1000) |
| `AZIMUTH` | `0` | Richting panelen: `0` zuid, `-45` zuidoost, `45` zuidwest, `-90` oost, `90` west |
| `TILT` | `35` | Hellingshoek in graden (plat dak ongeveer `10`–`15`) |
| `HANDS_ON_FROM` / `HANDS_ON_UNTIL` | `7` / `23` | Tussen welke uren je wasmachine en droger zelf aanzet |

Per apparaat aanpassen kan ook, met de naam in hoofdletters ervoor: bijvoorbeeld `EV_KWH=20`, `EV_HOURS=3`, `EV_FROM=18`, `EV_UNTIL=8` of `DISHWASHER_KWH=1.0`.

Gevorderd: `ENERGY_TAX` (energiebelasting excl. btw, standaard `0.0916`), `NET_METERING` (`auto` stopt met salderen op 1 jan 2027), `EXPORT_SHARE` (deel van de marktprijs dat je terugkrijgt voor teruglevering na 2027, standaard `1`), `NTFY_SERVER`, en Telegram via de secrets `TELEGRAM_BOT_TOKEN` en `TELEGRAM_CHAT_ID`.

## Hoe het werkt

- **Prijzen:** de day-ahead prijzen van morgen (EnergyZero, met Frank Energie als reserve). Alle dynamische leveranciers gebruiken dezelfde beursprijs; alleen de opslag verschilt.
- **Zon:** verwachting van [Forecast.Solar](https://forecast.solar) voor jouw dak. Zonnestroom die je zelf gebruikt telt als (bijna) gratis zodra salderen stopt.
- **Weer:** [Open-Meteo](https://open-meteo.com).
- ZonTijd rekent voor elk apparaat elk mogelijk starttijdstip door en kiest het goedkoopste. De droger komt altijd na de wasmachine.

Je gegevens blijven in je eigen GitHub-kopie. Er gaat niets naar de maker van ZonTijd.

---

## English

ZonTijd sends one message every afternoon with the cheapest times tomorrow to run your washer, dryer, dishwasher or charge the car, based on Dutch day-ahead prices, your own solar panels and the weather. It runs free on GitHub Actions in your own private copy.

**Setup:** click **Use this template** and make a private copy, install the [ntfy](https://ntfy.sh) app and subscribe to a hard-to-guess topic, add it as the secret `NTFY_TOPIC` under **Settings → Secrets and variables → Actions**, add the variables you need from the table above (set `LANGUAGE=en` for English), then press **Actions → ZonTijd daily → Run workflow** to get a test message.

## Licence

MIT. Free to use and share. Prices and forecasts come from free public services; please stay within their fair-use limits (one run a day is fine).
