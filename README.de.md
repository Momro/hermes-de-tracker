# Hermes Tracking (Home Assistant Custom Integration)

> **Sprache:** Deutsch (dieses Dokument) · [English version](README.md)

Custom Integration `hermes_tracking` für Home Assistant: Sendungsverfolgung für **Hermes Paket**
über den öffentlichen, **schlüssellosen Tracking-Endpunkt** des myhermes.de-Widgets
(`https://api.my-deliveries.de/tnt/v2/shipments/search/{sendungsnummer}`).
**Kein API-Key, kein Entwicklerkonto, kein Hermes-Konto nötig** — anders als bei DHL.

> Dieses Projekt ist vollständig **vibe coded** mit **Vibe** von Mistral AI.

## Voraussetzungen
- Sendungsnummern (14 Ziffern, teils mit führendem Buchstaben wie `H…`, insgesamt 14–20 Zeichen) —
  manuell eintragbar oder automatisch aus Mails (siehe unten)
- Optional: dediziertes IMAP-Postfach, in das Hermes-Benachrichtigungen weitergeleitet werden
  (Gmail: App-Passwort). Die Integration pollt es **selbst im einstellbaren Intervall**
  (1, 5, 15, 30 oder 60 Minuten; Default 15) und sammelt Sendungsnummern automatisch —
  kein externer Cron nötig.
- Hermes-Benachrichtigungen bekommst du, sofern der Absender deine E-Mail-Adresse mitgeteilt
  hat, oder du aktivierst sie unter myhermes.de → Sendungsverfolgung → „Benachrichtigungen
  erhalten" (einmalig pro Sendung oder dauerhaft für alle).
- **Absender-Allowlist** (Default `@myhermes.de,@hermesworld.de,@hermes.de`): nur Mails
  erlaubter Absender werden ausgewertet — `noreply@myhermes.de` = exakte Adresse,
  `@myhermes.de` = ganze Domain. **Wichtig:** Es kursieren viele Phishing-Mails im
  Hermes-Namen — die Allowlist bitte nicht abschalten.

## Installation
- `custom_components/hermes_tracking/` nach `/config/custom_components/` kopieren (z. B. per SMB), HA neu starten
- HA: Einstellungen → Geräte & Dienste → Integration hinzufügen → „Hermes Tracking"
- Config Flow: optional kommagetrennte Sendungsnummern, IMAP-Zugang (Host/Port/User/Pass/Postfach),
  Mail-Intervall + Pfad zur Tracking-Datei. **Kein API-Key-Feld.**

## Mehrere Einträge / Postfächer
- Pro Postfach einen eigenen Eintrag anlegen: Einstellungen → Geräte & Dienste → Integration hinzufügen → „Hermes Tracking" (beliebig oft wiederholbar)
- Einträge heißen automatisch `Hermes Tracking (<user>@<host>)`; dasselbe Postfach (User@Host/Postfach) kann nicht doppelt angelegt werden
- **Pro Eintrag eine eigene Tracking-Datei konfigurieren** (z. B. `/config/hermes_tracking_numbers_2.json`), damit sich die Einträge nicht dieselben Nummern teilen
- Entitäten und Geräte sind pro Eintrag getrennt (Unique-IDs enthalten die Eintrags-ID) — gleiche Sendungsnummern in zwei Einträgen kollidieren nicht

## Bestehenden Eintrag ändern
- HA: Einstellungen → Geräte & Dienste → **Hermes Tracking** → **Konfigurieren**
- Sendungsnummern direkt kommagetrennt eintragen
- IMAP-Passwort leer lassen, um das gespeicherte Passwort zu behalten
- IMAP-Host leeren, um den Mailbox-Scan zu deaktivieren
- Mail-Polling auf 1, 5, 15, 30 oder 60 Minuten einstellen
- **Unterordner:** Vollständigen Pfad angeben (z. B. `INBOX.Benachrichtigungen.Hermes`); das Trennzeichen hängt vom Server ab (`.` oder `/`)
- Nach dem Speichern lädt HA die Integration automatisch neu und erstellt die Entitäten

## Mails manuell prüfen
- Bei konfiguriertem IMAP erscheint der Button **„Mails jetzt prüfen“**.
- Der Button ignoriert das Intervall einmalig, liest ungelesene Mails und aktualisiert danach die Hermes-Sendungsdaten sofort.
- Neu gefundene Sendungen erhalten ohne weiteren Reload ihre Sensoren und Buttons.
- Fehler werden im HA-Log protokolliert; der manuelle Aufruf bricht mit einer Fehlermeldung ab.

## Sendungsnummern-Erkennung
- Gelesen werden nur **ungelesene** Mails im konfigurierten Postfach; verarbeitete Mails werden als gelesen markiert.
- Zuerst prüft die **Absender-Allowlist** die echte From-Adresse (Default `@myhermes.de,@hermesworld.de,@hermes.de`). **Bei weitergeleiteten Mails:** Steht statt Hermes deine eigene Adresse als Absender drin, trage diese zusätzlich ein (z. B. `@myhermes.de, user@example.org`).
- Gesucht wird in Betreff und Text (**Plaintext und HTML**) nach Mustern (in dieser Reihenfolge):
  1. Tracking-Links: `myhermes.de/…/sendungsinformation#<nummer>` und `…?suche=<nummer>`
  2. `Sendungsnummer(n): …` (auch mit HTML-Tags dazwischen)
  3. `H…`-Nummern (H + 16–19 Ziffern; kleines `h` wird zu `H` normalisiert)
  4. Fallback: genau 14-stellige Ziffernfolgen — nur wenn nichts Spezifischeres gefunden wurde (Kundennummern!)
- Alle Treffer müssen 14–20 alphanumerische Zeichen haben, sonst werden sie verworfen.

### Optionale Absender- und Empfängernamen
- **Absender:** kommt nach Möglichkeit aus den API-Daten (`atg`-Block, Quelle `hermes api`); das Format ist nicht offiziell dokumentiert, die Erkennung ist besteffort.
- **Aus Mails** (Quelle `imap mailwatch`): Empfänger aus der Anrede (`Hallo …,` / `Guten Tag …,`), Absender aus der Phrase `Ihre … Sendung ist unterwegs`. Andere Mail-Layouts werden ignoriert.
- Mail-Metadaten werden nur vergeben, wenn dieselbe Mail genau eine eindeutige Sendungsnummer enthält. API-Angaben haben Vorrang vor Mail-Angaben.
- Lokal in der Tracking-JSON werden ausschließlich Name und Quelle gespeichert. Volle Mails, Tracking-Links und Adressen werden nicht gespeichert.
- Die Sensoren `Hermes Absender <nr>` und `Hermes Empfänger <nr>` werden nur bei vorhandenem Namen erzeugt, auch nach einem späteren Scan.
- Es gilt weiterhin: Nur ungelesene Mails werden verarbeitet. Für einen erneuten Versuch eine geeignete Mail als ungelesen markieren und die manuelle Mail-Prüfung starten.

## Datenfluss (alles in der Integration)
```
Manuelle Nummern ───────────────────────────────┐
Hermes-Mail → IMAP-Postfach → mailscan (konfiguriertes Intervall, in HA) → /config/hermes_tracking_numbers.json
   → Coordinator liest Konfiguration + Datei → api.my-deliveries.de/tnt/v2/shipments/search/<nr> pro Nummer → Sensoren in HA
```

`tools/mailwatch.py` bleibt als Standalone-CLI für Dev/Tests (`--config` zeigt auf eine env-Datei,
nutzt dieselbe Extraktion aus `mailscan.py`).

## Entities
- Button `Mails jetzt prüfen` (integration-weit, nur mit IMAP-Konfiguration) — manueller Abruf auch bei pausierter Automatik
- Switch `Hermes Automatischer Mailabruf` (nur mit IMAP-Konfiguration) — startet/stoppt den zeitgesteuerten Abruf; Einstellung bleibt erhalten
- Sensor `Hermes Letzte API-Abfrage` — Zeitpunkt des letzten tatsächlichen API-Pollings (UTC)
- Binary Sensor `Hermes API-Abfrage erfolgreich` — AN bei Erfolg, AUS bei Fehler, neutral im Leerlauf (`status: idle`)
- Sensor `Hermes Letzter Mailabruf` (nur mit IMAP-Konfiguration) — Zeitpunkt des letzten Mailabrufs (UTC)
- Binary Sensor `Hermes Mailabruf erfolgreich` (nur mit IMAP-Konfiguration) — Ergebnis des letzten Abrufs; bei pausierter Automatik neutral (`status: disabled`)

### Pro Sendungsnummer
- Sensor `Hermes Status <nr>` — deutscher Statustext (`historyText` des neuesten Events); Attribute: status_code (kanonisch), parcel_status (Hermes-Rohcode), Events (Top 10), serviceUrl
- Sensor `Hermes letzter Scan <nr>` — neuester Event (Timestamp, Beschreibung, Rohcode)
- Sensor `Hermes Lieferzeitfenster <nr>` — formatiertes Zeitfenster aus `forecast` (`deliveryTimeFromUTC`/`deliveryTimeToUTC`, bei PaketShop-Sendungen `pickupReadyFromUTC`); ohne zusätzliche API-Aufrufe
- Bedingte Sensoren `Hermes Absender <nr>` und `Hermes Empfänger <nr>` — nur bei vorhandenem Namen
- Binary Sensor `Hermes in Zustellung <nr>` — AN während der Zustelltour (`DELIVERY_TOUR_STARTED`/`OUT_FOR_DELIVERY`/`NEXT_STOP`)
- Button `Paket löschen <nr>` — entfernt die Nummer aus Konfiguration/Tracking-Datei sowie alle Entitäten und das Sendungsgerät

Zugestellte Sendungen bleiben sieben Tage mit dem finalen Status **„Zugestellt“** sichtbar und werden in dieser Zeit nicht erneut abgefragt. Danach werden sie automatisch ausgeblendet; **„Paket löschen“** entfernt sie sofort vollständig.

## Status-Mapping
Der Endpunkt liefert je Event einen stabilen englischen `parcelStatus`-Code. Die Integration mappt
auf eigene kanonische Status: `registered` / `in_transit` / `out_for_delivery` / `at_pickup_point` /
`delivered` / `returning` / `problem` / `unknown`. **Unbekannte Codes werden `unknown`** (nie ein
falscher Status) — der deutsche Klartext steht trotzdem im Status-Sensor. Der lokale Text ist
`historyText`; das Feld `status` der API ist nur ein generischer Bucket (HAPPY/FINISHED) und wird
nicht ausgewertet. Zusätzlich gilt `parcelAttributes.delivered = true` als robustes Signal für
„Zugestellt“.

## API-Limit und Polling
- Innerhalb eines aktiven Lieferzeitfensters beträgt das Intervall 10 Minuten, sonst während der
  Zustellung 30 Minuten und im Normalbetrieb 60 Minuten.
- Anfragen haben mindestens 5 Sekunden Abstand; der Limiter wird von allen Einträgen geteilt.
- **Kein Tageslimit nötig** (schlüsselloser Endpunkt, kein API-Key). Bei HTTP 429 wird `Retry-After` berücksichtigt.
- Sind keine Sendungen abzufragen, wird die API nicht aufgerufen. Die API-Anzeige wechselt dann in den neutralen Leerlauf.
- **HTTP 404** ist normal: unbekannt oder noch nicht gescannt — laut Hermes kann es bis zu 5 Stunden
  nach der Übergabe dauern, bis Tracking-Daten erscheinen.
- **HTTP 403**: Die Hermes-WAF blockt manche IPs/Regionen. Die Integration meldet das als Fehler;
  teste ggf. von einem anderen Anschluss (Live-Test unten).
- Empfängeradresse, Gewicht und Live-Fahrerposition sind über diesen Endpunkt nicht (frei) verfügbar
  und daher nicht enthalten.

## Live-Test
```
python3 dev/test_tracking.py 02361129004354
```
Ohne Nummern werden alle aus `tracking_numbers.json` getestet. Das Script zeigt HTTP-Status,
Events, `forecast` und `atg` roh an — hilfreich, um neue Status-Codes oder Payload-Änderungen zu erkennen.

## Hinweise
- **Inoffizieller Endpunkt:** Der Endpunkt ist der des myhermes.de-Tracking-Widgets, nicht offiziell
  dokumentiert und kann sich jederzeit ändern. Diese Integration ist nicht mit Hermes verbunden,
  wird nicht von Hermes unterstützt — bitte dort keinen Support anfragen.
- Keine Secrets ins Repo committen — IMAP-Zugänge liegen lokal in `/vibe/keys/`
- Exakt-Treffer-Guard: Nur Sendungen, deren `barcode` exakt der angefragten Nummer entspricht
  (Groß-/Kleinschreibung egal), werden akzeptiert.
- Die beobachteten `parcelStatus`-Codewerte und die Endpunkt-Beschreibung sind u. a. aus der
  MIT-lizenzierten Integration [ha-parcel-integrations/ha-hermes](https://github.com/ha-parcel-integrations/ha-hermes)
  dokumentiert (deren eigenes Projekt, keine Abhängigkeit).

## Lizenz
Dieses Projekt steht unter der **Apache License 2.0** — siehe [LICENSE](LICENSE).
Copyright 2026 Momro
