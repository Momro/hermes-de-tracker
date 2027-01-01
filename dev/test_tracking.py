#!/usr/bin/env python3
"""Live-Test gegen den oeffentlichen Hermes-Tracking-Endpunkt (kein API-Key noetig).

Aufruf:
    python3 dev/test_tracking.py [sendungsnummer ...]

Ohne Nummern werden alle aus ../tracking_numbers.json getestet.
Endpunkt: https://api.my-deliveries.de/tnt/v2/shipments/search/{nummer}
  200 = JSON-Array (Element 0 = Sendung), 404 = unbekannt/noch nicht gescannt,
  400 = Format ungueltig, 403 = Zugriff verweigert.

Hinweis: Manche IPs/Regionen blockt die Hermes-WAF mit HTTP 403. In dem Fall
von einem anderen Anschluss aus erneut testen (z. B. direkt auf dem HA-Host).
Nach der Übergabe an Hermes kann es laut Hermes bis zu 5 Stunden dauern, bis
eine Sendungsnummer Tracking-Daten liefert (404 in der Zwischenzeit ist normal).
"""
import http.client
import json
import os
import sys
import urllib.error
import urllib.request

API_URL = "https://api.my-deliveries.de/tnt/v2/shipments/search/{nr}"
HEADERS = {
    "Accept": "application/json",
    "X-Language": "de",
    "Referer": "https://www.myhermes.de/",
}
HERE = os.path.dirname(os.path.abspath(__file__))
TRACKING_FILE = os.path.join(HERE, "..", "tracking_numbers.json")


def track(nr: str) -> list:
    req = urllib.request.Request(API_URL.format(nr=nr), headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def main() -> None:
    numbers = sys.argv[1:]
    if not numbers:
        with open(TRACKING_FILE, encoding="utf-8") as f:
            numbers = list(json.load(f).get("shipments", {}).keys())
    print(f"Teste {len(numbers)} Sendungsnummer(n) gegen {API_URL}")
    for nr in numbers:
        try:
            data = track(nr)
        except urllib.error.HTTPError as e:
            hint = ""
            if e.code == 403:
                hint = " (WAF blockt diese IP/Region — von einem anderen Anschluss testen)"
            elif e.code == 404:
                hint = " (unbekannt oder noch nicht gescannt — normal bis zu 5 h nach Übergabe)"
            elif e.code == 400:
                hint = " (Format ungültig)"
            print(f"{nr}: HTTP {e.code}{hint}")
            continue
        except (urllib.error.URLError, http.client.RemoteDisconnected, OSError) as e:
            print(f"{nr}: Verbindungsfehler: {e}")
            print("    (Netzwerk/Proxy blockt den Endpunkt — von einem anderen Anschluss testen)")
            continue
        if not isinstance(data, list) or not data:
            print(f"{nr}: keine Daten")
            continue
        parcel = data[0]
        barcode = str(parcel.get("barcode") or "")
        match = "EXAKT" if barcode.upper() == nr.upper() else f"ABWEICHEND (Barcode {barcode})"
        print(f"{nr} [{match}] keys={sorted(parcel.keys())}")
        attrs = parcel.get("parcelAttributes") or {}
        if attrs:
            print(f"    delivered={attrs.get('delivered')} deliveredTimestamp={attrs.get('deliveredTimestamp')}")
        forecast = parcel.get("forecast") or {}
        if forecast:
            print(f"    forecast={forecast}")
        atg = parcel.get("atg")
        if atg:
            print(f"    atg={atg}")
        for e in (parcel.get("parcelProgress") or [])[:5]:
            print(
                f"    - {e.get('timestamp')} {e.get('parcelStatus')} "
                f"{(e.get('historyText') or '')[:90]}"
            )


if __name__ == "__main__":
    main()
