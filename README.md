# Hermes Tracking (Home Assistant Custom Integration)

> **Language:** [Deutsch](README.de.md) · English (this document)

Custom integration `hermes_tracking` for Home Assistant: parcel tracking for **Hermes Paket**
via the public, **keyless tracking endpoint** of the myhermes.de widget
(`https://api.my-deliveries.de/tnt/v2/shipments/search/{tracking_number}`).
**No API key, no developer account, no Hermes account required** — unlike DHL.

> This project is fully **vibe coded** with **Vibe** by Mistral AI.

## Prerequisites
- Tracking numbers (14 digits, sometimes with a leading letter like `H…`, 14–20 characters total) —
  entered manually or collected automatically from mails (see below)
- Optional: a dedicated IMAP mailbox that Hermes notifications are forwarded to
  (Gmail: app password). The integration **polls it itself at a configurable interval**
  (1, 5, 15, 30 or 60 minutes; default 15) and collects tracking numbers automatically —
  no external cron needed.
- You receive Hermes notifications if the sender shared your email address, or you activate them
  at myhermes.de → tracking → "Receive notifications" (once per parcel or permanently for all).
- **Sender allowlist** (default `@myhermes.de,@hermesworld.de,@hermes.de`): only mails from allowed
  senders are evaluated — `noreply@myhermes.de` = exact address, `@myhermes.de` = whole domain.
  **Important:** many phishing mails circulate in Hermes' name — please do not disable the allowlist.

## Installation
- Copy `custom_components/hermes_tracking/` to `/config/custom_components/` (e.g. via SMB), restart HA
- HA: Settings → Devices & Services → Add integration → "Hermes Tracking"
- Config flow: optional comma-separated tracking numbers, IMAP access (host/port/user/pass/mailbox),
  mail interval + path to the tracking file. **No API key field.**

## Multiple entries / mailboxes
- Create one entry per mailbox: Settings → Devices & Services → Add integration → "Hermes Tracking" (repeatable)
- Entries are named `Hermes Tracking (<user>@<host>)` automatically; the same mailbox (user@host/mailbox) cannot be added twice
- **Configure a separate tracking file per entry** (e.g. `/config/hermes_tracking_numbers_2.json`) so entries do not share the same numbers
- Entities and devices are separated per entry (unique IDs contain the entry ID) — identical tracking numbers in two entries do not collide

## Changing an existing entry
- HA: Settings → Devices & Services → **Hermes Tracking** → **Configure**
- Enter tracking numbers directly, comma-separated
- Leave the IMAP password blank to keep the stored password
- Clear the IMAP host to disable the mailbox scan
- Set mail polling to 1, 5, 15, 30 or 60 minutes
- **Subfolders:** enter the full path (e.g. `INBOX.Notifications.Hermes`); the delimiter depends on the server (`.` or `/`)
- After saving, HA reloads the integration automatically and creates the entities

## Checking mails manually
- With IMAP configured, the button **"Check mails now"** appears.
- The button ignores the interval once, reads unread mails and then updates the Hermes data immediately.
- Newly found parcels get their sensors and buttons without another reload.
- Errors are logged to the HA log; a manual call aborts with an error message.

## Tracking number recognition
- Only **unread** mails in the configured mailbox are read; processed mails are marked as read.
- The **sender allowlist** checks the real From address first (default `@myhermes.de,@hermesworld.de,@hermes.de`). **For forwarded mails:** if your own address appears as sender instead of Hermes, add it as well (e.g. `@myhermes.de, user@example.org`).
- Subject and body (**plaintext and HTML**) are searched for patterns (in this order):
  1. Tracking links: `myhermes.de/…/sendungsinformation#<number>` and `…?suche=<number>`
  2. `Sendungsnummer(n): …` (also with HTML tags in between)
  3. `H…` numbers (H + 16–19 digits; lowercase `h` is normalized to `H`)
  4. Fallback: exactly 14-digit numbers — only when nothing more specific was found (customer numbers!)
- All matches must be 14–20 alphanumeric characters, otherwise they are discarded.

### Optional sender and recipient names
- **Sender:** taken from the API data where possible (`atg` block, source `hermes api`); the format is not officially documented, detection is best-effort.
- **From mails** (source `imap mailwatch`): recipient from the greeting (`Hallo …,` / `Guten Tag …,`), sender from the phrase `Ihre … Sendung ist unterwegs`. Other mail layouts are ignored.
- Mail metadata is only assigned when the same mail contains exactly one unambiguous tracking number. API data takes precedence over mail data.
- Only name and source are stored locally in the tracking JSON. Full mails, tracking links and addresses are not stored.
- The sensors `Hermes Absender <nr>` and `Hermes Empfänger <nr>` are only created when a name exists, including after a later scan.
- Only unread mails are processed. To retry, mark a suitable mail as unread and start the manual mail check.

## Data flow (everything inside the integration)
```
Manual numbers ───────────────────────────────┐
Hermes mail → IMAP mailbox → mailscan (configured interval, in HA) → /config/hermes_tracking_numbers.json
   → coordinator reads config + file → api.my-deliveries.de/tnt/v2/shipments/search/<nr> per number → sensors in HA
```

`tools/mailwatch.py` remains as a standalone CLI for dev/tests (`--config` points to an env file,
uses the same extraction from `mailscan.py`).

## Entities
- Button `Mails jetzt prüfen` (integration-wide, only with IMAP configuration) — manual retrieval even when automation is paused
- Switch `Hermes Automatischer Mailabruf` (only with IMAP configuration) — starts/stops scheduled retrieval; setting persists
- Sensor `Hermes Letzte API-Abfrage` — time of the last actual API poll (UTC)
- Binary sensor `Hermes API-Abfrage erfolgreich` — ON on success, OFF on error, neutral when idle (`status: idle`)
- Sensor `Hermes Letzter Mailabruf` (only with IMAP configuration) — time of the last mail retrieval (UTC)
- Binary sensor `Hermes Mailabruf erfolgreich` (only with IMAP configuration) — result of the last retrieval; neutral when automation is paused (`status: disabled`)

### Per tracking number
- Sensor `Hermes Status <nr>` — German status text (`historyText` of the newest event); attributes: status_code (canonical), parcel_status (Hermes raw code), events (top 10), serviceUrl
- Sensor `Hermes letzter Scan <nr>` — newest event (timestamp, description, raw code)
- Sensor `Hermes Lieferzeitfenster <nr>` — formatted time window from `forecast` (`deliveryTimeFromUTC`/`deliveryTimeToUTC`, for PaketShop parcels `pickupReadyFromUTC`); no extra API calls
- Conditional sensors `Hermes Absender <nr>` and `Hermes Empfänger <nr>` — only when a name exists
- Binary sensor `Hermes in Zustellung <nr>` — ON during the delivery tour (`DELIVERY_TOUR_STARTED`/`OUT_FOR_DELIVERY`/`NEXT_STOP`)
- Button `Paket löschen <nr>` — removes the number from configuration/tracking file plus all entities and the parcel device

Delivered parcels stay visible for seven days with the final status **"Zugestellt"** and are not
polled again during that time. Afterwards they are hidden automatically; **"Paket löschen"** removes
them immediately and completely.

## Status mapping
The endpoint delivers a stable English `parcelStatus` code per event. The integration maps to its own
canonical statuses: `registered` / `in_transit` / `out_for_delivery` / `at_pickup_point` /
`delivered` / `returning` / `problem` / `unknown`. **Unknown codes become `unknown`** (never a wrong
status) — the German plain text is still shown in the status sensor. The localized text is
`historyText`; the API's `status` field is only a generic bucket (HAPPY/FINISHED) and is not
evaluated. Additionally, `parcelAttributes.delivered = true` counts as a robust "delivered" signal.

## API limits and polling
- Within an active delivery window the interval is 10 minutes, otherwise 30 minutes during delivery
  and 60 minutes in normal operation.
- Requests are at least 5 seconds apart; the limiter is shared by all entries.
- **No daily limit needed** (keyless endpoint, no API key). On HTTP 429 `Retry-After` is honored.
- If there are no parcels to query, the API is not called. The API indicator then switches to neutral idle.
- **HTTP 404** is normal: unknown or not yet scanned — according to Hermes it can take up to 5 hours
  after handover before tracking data appears.
- **HTTP 403**: the Hermes WAF blocks some IPs/regions. The integration reports this as an error;
  test from another connection if needed (live test below).
- Recipient address, weight and live driver position are not (openly) available via this endpoint
  and are therefore not included.

## Live test
```
python3 dev/test_tracking.py 02361129004354
```
Without numbers, all from `tracking_numbers.json` are tested. The script shows HTTP status, events,
`forecast` and `atg` raw — helpful to spot new status codes or payload changes.

## Notes
- **Unofficial endpoint:** the endpoint is the one used by the myhermes.de tracking widget, not
  officially documented and can change at any time. This integration is not affiliated with Hermes
  and is not supported by Hermes — please do not contact Hermes for support.
- Do not commit secrets — IMAP credentials live locally in `/vibe/keys/`
- Exact-match guard: only parcels whose `barcode` exactly matches the requested number
  (case-insensitive) are accepted.
- The observed `parcelStatus` code values and the endpoint description are documented i. a. in the
  MIT-licensed integration [ha-parcel-integrations/ha-hermes](https://github.com/ha-parcel-integrations/ha-hermes)
  (a separate project, no dependency).

## License
This project is licensed under the **Apache License 2.0** — see [LICENSE](LICENSE).
Copyright 2026 Momro
