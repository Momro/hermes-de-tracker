#!/usr/bin/env python3
"""
mailwatch.py — Hermes-Sendungsnummern aus einem dedizierten Postfach einsammeln.

Idee: Im Hauptpostfach einen Filter einrichten, der Hermes-Benachrichtigungen
(Paketankündigung, Zustellhinweis, PaketShop-Info ...) an ein eigenes Postfach
weiterleitet. Dieses Script pollt das Postfach per IMAP und extrahiert die
Sendungsnummern aus den Mails. Die Extraktion kommt aus mailscan.py (nur
stdlib, gleiche Muster wie die HA-Integration).

Config (nicht im Chat pasten!): /vibe/keys/mail-imap.txt, chmod 600, Format:
    IMAP_HOST=imap.gmail.com
    IMAP_PORT=993
    MAIL_USER=postfach@example.com
    MAIL_PASS=<app-passwort>
    MAILBOX=INBOX
    OUT_FILE=/vibe/hermes/tracking_numbers.json
    ALLOWED_SENDERS=@myhermes.de,@hermesworld.de,@hermes.de   (optional)

Aufruf:
    python3 mailwatch.py --once          # einmalig (cron)
    python3 mailwatch.py --interval 300  # alle 5 Minuten dauerhaft
"""
import argparse
import logging
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mailscan import fetch_new_shipments, merge_into_json

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("mailwatch")

KEYS_FILE = "/vibe/keys/mail-imap.txt"


def load_config(path: str = KEYS_FILE) -> dict:
    cfg = {}
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                cfg[k.strip()] = v.strip()
    for req in ("IMAP_HOST", "MAIL_USER", "MAIL_PASS"):
        if req not in cfg:
            raise SystemExit(f"Config fehlt: {req} in {path}")
    cfg.setdefault("IMAP_PORT", "993")
    cfg.setdefault("MAILBOX", "INBOX")
    cfg.setdefault("OUT_FILE", "/vibe/hermes/tracking_numbers.json")
    return cfg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true", help="einmalig laufen (für cron)")
    ap.add_argument("--interval", type=int, default=0, help="Sekunden zwischen Läufen (0 = nur --once)")
    ap.add_argument("--config", default=KEYS_FILE)
    args = ap.parse_args()
    cfg = load_config(args.config)
    allowed = [
        s.strip() for s in cfg.get("ALLOWED_SENDERS", "").split(",") if s.strip()
    ] or None
    while True:
        try:
            shipments = fetch_new_shipments(cfg, True, allowed)
            if shipments:
                changed = merge_into_json(cfg["OUT_FILE"], shipments)
                log.info("%d Nummern gefunden, %d geändert", len(shipments), changed)
            elif args.once:
                log.info("keine neuen Nummern")
        except Exception as e:
            log.error("Fehler: %s", e)
        if args.once or args.interval <= 0:
            break
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
