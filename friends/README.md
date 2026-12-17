# Friends

One JSON file per friend, made with the setup form ("Makkelijk"), e.g. `jan.json`:

```
{"NTFY_TOPIC":"zontijd-ab12cd34","LANGUAGE":"nl","SUPPLIER":"tibber","CONTRACT":"dynamic","APPLIANCES":"washer,dryer"}
```

Or by email (`ALERTS` = `ntfy`, `email` or `both`; needs `MAIL_API` + `MAIL_TOKEN` or `RESEND_KEY` + `MAIL_FROM` in your copy):

```
{"ALERTS":"email","EMAIL":"jan@example.nl","LANGUAGE":"nl","CONTRACT":"dynamic","APPLIANCES":"washer,dryer"}
```

Keep friend files in your own private copy, not in the shared template.

## People who sign up themselves (zontijd.nl)

With `MAIL_API` + `MAIL_TOKEN` set, the daily run also sends the plan to everyone who signed up on
zontijd.nl/setup/ and confirmed their email (the ZonTijd Worker keeps that list; see `sh setup_free.sh`
in the zontijd repo). Set the variable `FREE_SIGNUPS` to `off` to skip them in this copy.
