# ZonTijd ⚡☀️

🇳🇱 [Nederlands](README.md) · 🇬🇧 English

**Smart electricity use for Dutch homes with solar panels and an electric car.** One message every afternoon with tomorrow's cheapest times, and answers to the big questions of 2027.

- 🔋 **Do I need a home battery?** Worked out from your own yearly energy bill, including the payback time.
- 🏠 **Does a heat pump or insulation pay off?** After ISDE subsidy, on your own gas use: what it costs, what it saves and when you get it back.
- 📑 **Dynamic or fixed contract?** A fair comparison on your own usage. ZonTijd sells no energy, so the advice is neutral.
- 📜 **Keeps up with the rules.** Net metering (salderen) ends on 1 January 2027, and feed-in costs and energy tax keep changing: ZonTijd fetches the newest rules and rates every day.
- ☀️ **Built for solar panels.** Know when to use your own power yourself.
- 🚗 **Built for electric cars.** Charge in the cheapest or sunniest hours.
- 🏷️ **Every supplier, every contract.** 15 suppliers; dynamic, day/night or fixed.
- 📱 **No smart devices needed.** Just a message on your phone; your old washing machine is fine.
- 🔒 **Free and private.** No meter readings needed, and your data is never sold.

New here? Start with the short guide: [how to start](https://zontijd.nl/start/?lang=en).

It runs free on GitHub Actions, with no server. There are two ways to use it:

- **Easy (no GitHub):** fill in the setup form, send the code to whoever runs ZonTijd for you, and install ntfy. See [Friends without GitHub](#friends-without-github).
- **Your own copy:** make your own copy of this repository. See [Setup](#setup-about-15-minutes).

All messages are available in English: set `LANGUAGE` to `en` (the form does this when you pick English).

```
⚡ ZonTijd for Tuesday 1 Dec
⛅ Tomorrow: partly cloudy, 7°C, 3.0 h sun
🔆 Expected solar: about 8 kWh
👕 Washer: 10:00–12:00 (100% solar, saves ~€0.19 vs worst time)
🌀 Dryer: 12:00–14:00 (100% solar, saves ~€0.76 vs worst time)
🚗 EV charging: 01:00–05:00 (saves ~€3.73 vs worst time)
🚫 Avoid: 17:00, 18:00, 19:00
```

## Setup (about 15 minutes)

1. **GitHub account.** Create one for free at [github.com](https://github.com/signup) if you don't have one.
2. **Your own copy.** At the top of this page, click **Use this template → Create a new repository**. Pick a name (for example `zontijd`) and set it to **Private**.
3. **ntfy app.** Install [ntfy](https://ntfy.sh) on your phone (Android or iPhone). Tap **+** and subscribe to your own hard-to-guess topic, such as `zontijd-anna-8h3k2q`. Anyone who knows this word can read your messages, so make it unique.
4. **Enter your settings.** Use the [setup form](https://zontijd.nl/setup/) (switch it to English, choose "Myself") or the table below. In your copy: **Settings → Secrets and variables → Actions**.
   - Tab **Secrets** → **New repository secret**: name `NTFY_TOPIC`, value your ntfy topic.
   - Tab **Variables** → **New repository variable**: add the settings below that you need. Add `LANGUAGE` = `en` for English messages.
5. **Test.** Go to **Actions → ZonTijd daily → Run workflow**. Your first message arrives within a minute. After that it comes every day at about 14:30.

Test not working? In Actions, click the red run and then "Send tomorrow's plan" to see the error. A red run before step 4 is normal: ZonTijd doesn't yet know where to send the message.

## Settings

Everything is optional except `NTFY_TOPIC` (or `EMAIL`, or Telegram). Numbers may use a dot or a comma.

| Name | Example | What it does |
| --- | --- | --- |
| `LANGUAGE` | `en` | Language of all messages: `nl` (Dutch, default) or `en` (English) |
| `CONTRACT` | `dynamic` | Your contract: `dynamic` (hourly prices), `dayNight` (off-peak/peak) or `fixed` (one price) |
| `TOU_RATES` | `23-7=0.21,*=0.27` | Only for `dayNight`: price per kWh **incl. VAT** per time band; `*` is the rest of the day |
| `FIXED_PRICE` | `0.27` | Only for `fixed`: your price per kWh incl. VAT |
| `DYNAMIC_FROM` | `2027-02-01` | For `dayNight`/`fixed`: the date you switch to dynamic. ZonTijd switches by itself |
| `SUPPLIER` | `tibber` | Your supplier, for the right markup and feed-in terms: `anwb`, `budget`, `coolblue`, `easyenergy`, `eneco`, `energiedirect`, `essent`, `frank`, `greenchoice`, `nextenergy`, `pure`, `tibber`, `vandebron`, `vattenfall`, `zonneplan` |
| `SUPPLIER_MARKUP` | `0.02` | For dynamic: purchase markup per kWh **excl. VAT**. Only needed if your supplier isn't listed or you know the exact figure |
| `APPLIANCES` | `washer,dryer,ev` | Which appliances: `washer`, `dryer`, `dishwasher`, `ev`, `boiler` |
| `LAT` / `LON` | `52.26` / `4.63` | Location (2 decimals is enough). Needed for sun and weather |
| `KWP` | `4.3` | Panel power in kWp (number of panels × watt-peak ÷ 1000) |
| `AZIMUTH` | `0` | Panel direction: `0` south, `-45` south-east, `45` south-west, `-90` east, `90` west |
| `TILT` | `35` | Tilt in degrees (flat roof about `10`–`15`) |
| `YEAR_IMPORT_KWH` / `YEAR_EXPORT_KWH` | `2800` / `2400` | From your yearly bill: electricity bought and solar sent back per year. Turns on the battery and contract checks |
| `YEAR_GAS_M3` | | Gas per year (m³) from your yearly bill. Turns on the "is it worth it?" check. Optional: `HOUSE_M2` (living area, default `120`), `INSULATED` (what you already have: `roof,wall,floor,glass`), `GAS_PRICE` (default `1.26`) |
| `HANDS_ON_FROM` / `HANDS_ON_UNTIL` | `7` / `23` | Hours between which you start the washer and dryer yourself |

Per appliance you can also adjust, with its name in capitals in front: for example `EV_KWH=20`, `EV_HOURS=3`, `EV_FROM=18`, `EV_UNTIL=8` or `DISHWASHER_KWH=1.0`.

Advanced: `ENERGY_TAX` (energy tax excl. VAT; follows the 2027 rate automatically), `NET_METERING` (`auto` stops net metering on 1 Jan 2027), `FEEDIN_ADJ` (dynamic: amount on top of the market price per exported kWh from 2027; negative = feed-in costs), `EXPORT_PRICE` (fixed contract: net payment per exported kWh from 2027), `COMPARE_FIXED_PRICE`, `AUTO_UPDATE` (`off` stops fetching the newest rules), `NTFY_SERVER`, and Telegram via the secrets `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`.

## Friends without GitHub

One ZonTijd can send messages for you and for friends. Don't put friends in this template repository (anyone who copies the template gets those files too); put them in your own copy.

1. Make your own copy once: **Use this template → Create a new repository**, for example `zontijd-friends`, **Private**.
2. Send your friend the link to the setup form. They choose "Easy", fill it in and send you the code.
3. In your copy: **Add file → Create new file**. Name: `friends/anna.json`. Paste only the line that starts with `{`. Click **Commit changes**.

From the next afternoon Anna gets her own message every day, in the language she picked. Delete the file to stop. Your friend shares their rough location and contract with you; nothing goes to anyone else.

**Email instead of (or next to) ntfy.** In the form each friend picks email, the ntfy app or both (`ALERTS` and `EMAIL` in their file). Email is easiest for non-technical friends: nothing to install. To send email, your copy needs one of these (Settings → Secrets and variables → Actions):
- the ZonTijd mail service: variable `MAIL_API` and secret `MAIL_TOKEN` (from whoever runs zontijd.nl, made with `setup_mail.sh`). Every mail gets a one-click unsubscribe link.
- or your own [Resend](https://resend.com) account: secrets `RESEND_KEY` and `MAIL_FROM` (for example `ZonTijd <zontijd@yourdomain.com>`). Unsubscribe = reply STOP.

Set the secret `WARN_TOPIC` to your own ntfy topic to get a warning when emails are refused, for example past the daily limit of your mail account. The run also turns red.

Email gets the daily plan and the extra messages below. Nothing set = ntfy only, as before.

## Extra messages

- **Monthly summary** (1st of every month): roughly how much you could have saved by following every tip, compared with running your appliances at a random time.
- **2027 and battery check** (1 Jan, Apr, Jul, Oct and Dec, if `YEAR_IMPORT_KWH` and `YEAR_EXPORT_KWH` are set): what the end of net metering costs you per year, and what four home batteries would save and when they pay for themselves. An estimate from your yearly figures and an average solar year.
- **Is it worth it?** (1 Jan, Apr, Jul, Oct and 10 Dec, if `YEAR_GAS_M3` is set): whether a hybrid or all-electric heat pump, roof, cavity wall and floor insulation, HR++ glass, a home battery or more solar panels pay for themselves after ISDE subsidy. Until 31 Dec 2026 it also says how much heat-pump subsidy you keep by buying this year. Subsidy amounts sit in one table at the top of `loonhet.py`, per year.
- **Contract check** (1 December, same yearly figures): what you pay per year on your current contract, on a dynamic contract (also in an expensive year) and on dynamic while following the tips, with advice. Monthly fixed fees are not included. If you're already on dynamic, it compares with a fixed offer (`COMPARE_FIXED_PRICE`, default `0.26`).

Try them now: **Actions → ZonTijd daily → Run workflow** and pick `battery`, `contract`, `savings` or `upgrades` under "Also send".

## Suppliers

Markups and feed-in terms per supplier are estimates from November 2026 (excl. VAT) and change regularly. See `SUPPLIERS` in `zontijd.py`, or set `SUPPLIER_MARKUP`, `FEEDIN_ADJ` or `EXPORT_PRICE` to override them.

## How it works

- **Prices:** tomorrow's Dutch day-ahead prices (EnergyZero, with Frank Energie and Energy-Charts as backup). All dynamic suppliers use the same market price; only the markup differs.
- **Sun:** forecast from [Forecast.Solar](https://forecast.solar) for your roof. Solar you use yourself counts as (almost) free once net metering ends.
- **Weather:** [Open-Meteo](https://open-meteo.com).
- For each appliance ZonTijd tries every possible start time and picks the cheapest. The dryer always comes after the washer.

Your data stays in your own GitHub copy. Nothing goes to the maker of ZonTijd.

## Licence

MIT. Free to use and share. Prices and forecasts come from free public services; please stay within their fair-use limits (one run a day is fine).
