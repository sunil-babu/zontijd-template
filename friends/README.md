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
