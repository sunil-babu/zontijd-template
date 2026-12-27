# ZonTijd ⚡☀️

🇳🇱 Nederlands · 🇬🇧 [English](README.en.md)

**Slim omgaan met stroom, voor huizen met zonnepanelen en een elektrische auto.** Elke middag één bericht met de goedkoopste momenten voor morgen, en de antwoorden op de grote vragen van 2027.

- 🔋 **Heb ik een thuisbatterij nodig?** Uitgerekend met de cijfers van je eigen jaarafrekening, inclusief terugverdientijd.
- 🏠 **Loont een warmtepomp of isolatie?** Na ISDE-subsidie, op jouw gasverbruik: wat het kost, wat het oplevert en wanneer je het terug hebt.
- 📑 **Dynamisch of vast contract?** Een eerlijke vergelijking op jouw verbruik. ZonTijd verkoopt geen stroom, dus het advies is neutraal.
- 📜 **Bij met de regels.** Salderen stopt op 1 januari 2027, terugleverkosten en energiebelasting veranderen: ZonTijd haalt elke dag de nieuwste regels en tarieven op.
- ☀️ **Gemaakt voor zonnepanelen.** Weet wanneer je je eigen stroom het beste zelf gebruikt.
- 🚗 **Gemaakt voor elektrische auto's.** Laad op de goedkoopste of zonnigste uren.
- 🏷️ **Elke leverancier, elk contract.** 15 leveranciers, dynamisch, dal/piek of vast.
- 📱 **Geen slimme apparaten nodig.** Gewoon een bericht op je telefoon; je oude wasmachine is prima.
- 🔒 **Gratis en privé.** Geen meterstanden nodig, je gegevens worden nergens verkocht.

Nieuw? Begin met de korte uitleg: [zo begin je](https://zontijd.nl/start/).

Het draait gratis op GitHub Actions, zonder server. Er zijn twee manieren:

- **Makkelijk (zonder GitHub):** vul het instellingenformulier in, stuur de code naar degene die ZonTijd voor je regelt en installeer ntfy. Zie [Vrienden zonder GitHub](#vrienden-zonder-github).
- **Zelf:** maak een eigen kopie van deze repo. Zie [Installeren](#installeren-ongeveer-15-minuten).

```
⚡ ZonTijd voor dinsdag 1 dec
⛅ Morgen: half bewolkt, 7°C, 3,0 u zon
🔆 Verwachte zonnestroom: ongeveer 8 kWh
👕 Wasmachine: 10:00–12:00 (100% zon, bespaart ~€0,19 t.o.v. duurste moment)
🌀 Droger: 12:00–14:00 (100% zon, bespaart ~€0,76 t.o.v. duurste moment)
🚗 Auto laden: 01:00–05:00 (bespaart ~€3,73 t.o.v. duurste moment)
🚫 Liever niet: 17:00, 18:00, 19:00
```

## Installeren (ongeveer 15 minuten)

1. **GitHub-account.** Maak er gratis een aan op [github.com](https://github.com/signup) als je die nog niet hebt.
2. **Eigen kopie.** Klik bovenaan deze pagina op **Use this template → Create a new repository**. Kies een naam (bijvoorbeeld `zontijd`) en zet hem op **Private**.
3. **ntfy-app.** Installeer [ntfy](https://ntfy.sh) op je telefoon (Android of iPhone). Tik op **+** en abonneer je op een eigen, moeilijk te raden onderwerp, zoals `zontijd-jan-8h3k2q`. Iedereen die dit woord kent kan je berichten lezen, dus maak het uniek.
4. **Instellingen invullen.** Gebruik het [instellingenformulier](https://zontijd.nl/setup/) (kies "Zelf") of de tabel hieronder. In je kopie: **Settings → Secrets and variables → Actions**.
   - Tab **Secrets** → **New repository secret**: naam `NTFY_TOPIC`, waarde je ntfy-onderwerp.
   - Tab **Variables** → **New repository variable**: voeg de instellingen hieronder toe die je nodig hebt.
5. **Testen.** Ga naar **Actions → ZonTijd daily → Run workflow**. Binnen een minuut krijg je het eerste bericht. Daarna komt het elke dag rond 14:30.

Werkt de test niet? Klik in Actions op de rode run en daarna op "Send tomorrow's plan" om de foutmelding te zien. Een rode run vóór stap 4 is normaal: dan weet ZonTijd nog niet waar het bericht heen moet.

## Instellingen

Alles is optioneel, behalve `NTFY_TOPIC` (of `EMAIL`, of Telegram). Getallen mogen met punt of komma.

| Naam | Voorbeeld | Wat het doet |
| --- | --- | --- |
| `LANGUAGE` | `nl` | Taal van alle berichten: `nl` (Nederlands) of `en` (English) |
| `CONTRACT` | `dynamic` | Je contract: `dynamic` (uurprijzen), `dayNight` (dal/piek) of `fixed` (één vaste prijs) |
| `TOU_RATES` | `23-7=0.21,*=0.27` | Alleen bij `dayNight`: prijs per kWh **incl. btw** per tijdvak; `*` is de rest van de dag |
| `FIXED_PRICE` | `0.27` | Alleen bij `fixed`: je prijs per kWh incl. btw |
| `DYNAMIC_FROM` | `2027-02-01` | Bij `dayNight`/`fixed`: datum waarop je overstapt naar dynamisch. ZonTijd schakelt dan zelf om |
| `SUPPLIER` | `tibber` | Je leverancier, voor de juiste opslag en terugleververgoeding: `anwb`, `budget`, `coolblue`, `easyenergy`, `eneco`, `energiedirect`, `essent`, `frank`, `greenchoice`, `nextenergy`, `pure`, `tibber`, `vandebron`, `vattenfall`, `zonneplan` |
| `SUPPLIER_MARKUP` | `0.02` | Bij dynamisch: inkoopvergoeding per kWh **excl. btw**. Alleen nodig als je leverancier niet in de lijst staat of je het precies weet |
| `APPLIANCES` | `washer,dryer,ev` | Welke apparaten: `washer`, `dryer`, `dishwasher`, `ev`, `boiler` |
| `LAT` / `LON` | `52.26` / `4.63` | Locatie (2 decimalen is genoeg). Nodig voor zon en weer |
| `KWP` | `4.3` | Vermogen van je panelen in kWp (aantal panelen × wattpiek ÷ 1000) |
| `AZIMUTH` | `0` | Richting panelen: `0` zuid, `-45` zuidoost, `45` zuidwest, `-90` oost, `90` west |
| `TILT` | `35` | Hellingshoek in graden (plat dak ongeveer `10`–`15`) |
| `YEAR_IMPORT_KWH` / `YEAR_EXPORT_KWH` | `2800` / `2400` | Van je jaarafrekening: stroom van het net en teruglevering per jaar. Zet de 2027- en batterij-check aan |
| `YEAR_GAS_M3` | | Gas per jaar (m³) van je jaarafrekening. Zet de "Loont het?"-check aan. Optioneel: `HOUSE_M2` (woonoppervlak, standaard `120`), `INSULATED` (wat je al hebt: `roof,wall,floor,glass`), `GAS_PRICE` (standaard `1.26`) |
| `HANDS_ON_FROM` / `HANDS_ON_UNTIL` | `7` / `23` | Tussen welke uren je wasmachine en droger zelf aanzet |

Per apparaat aanpassen kan ook, met de naam in hoofdletters ervoor: bijvoorbeeld `EV_KWH=20`, `EV_HOURS=3`, `EV_FROM=18`, `EV_UNTIL=8` of `DISHWASHER_KWH=1.0`.

Gevorderd: `ENERGY_TAX` (energiebelasting excl. btw, standaard `0.0916`), `NET_METERING` (`auto` stopt met salderen op 1 jan 2027), `FEEDIN_ADJ` (dynamisch: bedrag bovenop de marktprijs per teruggeleverde kWh vanaf 2027; negatief = terugleverkosten), `EXPORT_PRICE` (vast contract: netto vergoeding per teruggeleverde kWh vanaf 2027), `NTFY_SERVER`, en Telegram via de secrets `TELEGRAM_BOT_TOKEN` en `TELEGRAM_CHAT_ID`.

## Vrienden zonder GitHub

Eén ZonTijd kan berichten sturen voor jou én voor vrienden. Zet vrienden niet in deze template-repo (wie de template kopieert, krijgt die bestanden mee), maar in je eigen kopie.

1. Maak één keer je eigen kopie: **Use this template → Create a new repository**, bijvoorbeeld `zontijd-vrienden`, **Private**.
2. Stuur je vriend de link naar het instellingenformulier. Je vriend kiest "Makkelijk", vult het in en stuurt je de code.
3. In je kopie: **Add file → Create new file**. Naam: `friends/jan.json`. Plak alleen de regel die met `{` begint. Klik **Commit changes**.

Vanaf de volgende middag krijgt Jan elke dag zijn eigen bericht. Verwijder het bestand om te stoppen. Je vriend deelt hiermee zijn ongeveer-locatie en contract met jou; er gaat niets naar anderen.

**E-mail in plaats van (of naast) ntfy.** In het formulier kiest elke vriend e-mail, de ntfy-app of allebei (`ALERTS` en `EMAIL` in zijn bestand). E-mail is het makkelijkst voor niet-technische vrienden: niets te installeren. Om te mailen heeft je kopie een van deze nodig (Settings → Secrets and variables → Actions):
- de ZonTijd-maildienst: variabele `MAIL_API` en secret `MAIL_TOKEN` (van wie zontijd.nl beheert, gemaakt met `setup_mail.sh`). Elke mail krijgt een afmeldlink met één klik.
- of je eigen [Resend](https://resend.com)-account: secrets `RESEND_KEY` en `MAIL_FROM` (bijvoorbeeld `ZonTijd <zontijd@jouwdomein.nl>`). Afmelden = antwoorden met STOP.

Zet je eigen ntfy-topic in het secret `WARN_TOPIC` voor een waarschuwing als mails geweigerd worden, bijvoorbeeld boven de daglimiet van je mailaccount. De run wordt dan ook rood.

Per e-mail komen het dagplan en de extra berichten hieronder. Niets ingesteld = alleen ntfy, zoals voorheen.

## Extra berichten

- **Maandoverzicht** (elke 1e van de maand): hoeveel je ongeveer had kunnen besparen als je alle tips volgde, vergeleken met de apparaten op een willekeurig moment aanzetten.
- **2027- en batterij-check** (1 jan, apr, jul, okt en dec, als `YEAR_IMPORT_KWH` en `YEAR_EXPORT_KWH` zijn ingevuld): wat het einde van salderen je per jaar kost, en wat vier thuisbatterijen opleveren en wanneer ze zich terugverdienen. Een schatting op basis van je jaarcijfers en een gemiddeld zonjaar.

- **Loont het?** (1 jan, apr, jul, okt en 10 dec, als `YEAR_GAS_M3` is ingevuld): of een hybride of volledig elektrische warmtepomp, dak-, spouwmuur- en vloerisolatie, HR++ glas, een thuisbatterij of extra zonnepanelen zich terugverdienen na ISDE-subsidie. Tot 31 dec 2026 ook hoeveel warmtepompsubsidie je houdt door nog dit jaar te kopen. De subsidiebedragen staan in één tabel bovenaan `loonhet.py`, per jaar.
- **Contract-check** (1 december, met dezelfde jaarcijfers): wat je per jaar betaalt op je huidige contract, op een dynamisch contract (ook in een duur jaar) en dynamisch als je de tips volgt, met een advies. Vaste kosten per maand tellen niet mee. Zit je al dynamisch, dan vergelijkt hij met een vast aanbod (`COMPARE_FIXED_PRICE`, standaard `0.26`).

Meteen proberen: **Actions → ZonTijd daily → Run workflow** en kies bij "Also send" `battery`, `contract`, `savings` of `upgrades`.

## Leveranciers

De opslag en terugleververgoeding per leverancier zijn schattingen van november 2026 (excl. btw) en veranderen regelmatig. Zie `SUPPLIERS` in `zontijd.py`, of zet `SUPPLIER_MARKUP`, `FEEDIN_ADJ` of `EXPORT_PRICE` om ze te overschrijven. De energiebelasting gaat vanzelf naar het 2027-tarief.

## Hoe het werkt

- **Prijzen:** de day-ahead prijzen van morgen (EnergyZero, met Frank Energie en Energy-Charts als reserve). Alle dynamische leveranciers gebruiken dezelfde beursprijs; alleen de opslag verschilt.
- **Zon:** verwachting van [Forecast.Solar](https://forecast.solar) voor jouw dak. Zonnestroom die je zelf gebruikt telt als (bijna) gratis zodra salderen stopt.
- **Weer:** [Open-Meteo](https://open-meteo.com).
- ZonTijd rekent voor elk apparaat elk mogelijk starttijdstip door en kiest het goedkoopste. De droger komt altijd na de wasmachine.

Je gegevens blijven in je eigen GitHub-kopie. Er gaat niets naar de maker van ZonTijd.

## Licentie

MIT. Vrij te gebruiken en te delen. Prijzen en verwachtingen komen van gratis openbare diensten; blijf binnen hun fair-use-grenzen (één run per dag is prima).
