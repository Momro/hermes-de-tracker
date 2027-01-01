from datetime import timedelta
import logging

DOMAIN = "hermes_tracking"
LOGGER = logging.getLogger(__package__)

# Hermes Paket Sendungsverfolgung: oeffentlicher, schluesselloser Endpunkt des
# myhermes.de-Tracking-Widgets. Kein API-Key und kein Konto noetig.
# 200 = JSON-Array (Element 0 = Sendung), 404 = unbekannt/noch nicht gescannt,
# 400 = Format ungueltig, 403 = Zugriff verweigert (z. B. WAF/Regionssperre).
TRACK_API_URL = "https://api.my-deliveries.de/tnt/v2/shipments/search/{tracking_number}"
TRACKING_URL = "https://www.myhermes.de/empfangen/sendungsverfolgung/sendungsinformation#{tracking_number}"

CONF_TRACKING_FILE = "tracking_file"
CONF_TRACKING_NUMBERS = "tracking_numbers"
DEFAULT_TRACKING_FILE = "/config/hermes_tracking_numbers.json"

# IMAP-Postfach-Scan (Sendungsnummern aus Hermes-Mails), optional — alles in der Integration
CONF_IMAP_HOST = "imap_host"
CONF_IMAP_PORT = "imap_port"
CONF_IMAP_USER = "imap_user"
CONF_IMAP_PASS = "imap_pass"
CONF_IMAP_MAILBOX = "imap_mailbox"
CONF_MAIL_SCAN_INTERVAL = "mail_scan_interval"
CONF_MAIL_SCAN_ENABLED = "mail_scan_enabled"
DEFAULT_MAIL_SCAN_ENABLED = True
DEFAULT_IMAP_PORT = 993
DEFAULT_IMAP_MAILBOX = "INBOX"
DEFAULT_MAIL_SCAN_INTERVAL = 15
MAIL_SCAN_INTERVAL_CHOICES = (1, 5, 15, 30, 60)
IMAP_CONF_KEYS = (CONF_IMAP_HOST, CONF_IMAP_PORT, CONF_IMAP_USER, CONF_IMAP_PASS, CONF_IMAP_MAILBOX)

# Absender-Allowlist fuer den IMAP-Scan (Komma-getrennt; '@myhermes.de' = ganze Domain)
CONF_ALLOWED_SENDERS = "allowed_senders"
DEFAULT_ALLOWED_SENDERS = "@myhermes.de,@hermesworld.de,@hermes.de"

UPDATE_INTERVAL_NORMAL = timedelta(minutes=60)
UPDATE_INTERVAL_DELIVERY = timedelta(minutes=30)
UPDATE_INTERVAL_DELIVERY_WINDOW = timedelta(minutes=10)
API_REQUEST_INTERVAL = timedelta(seconds=5)
API_RATE_LIMITER_KEY = f"{DOMAIN}_rate_limiter"
DELIVERED_RETENTION = timedelta(days=7)

# Kanonische Status (eigene Vokabel der Integration)
STATUS_REGISTERED = "registered"
STATUS_IN_TRANSIT = "in_transit"
STATUS_OUT_FOR_DELIVERY = "out_for_delivery"
STATUS_AT_PICKUP_POINT = "at_pickup_point"
STATUS_DELIVERED = "delivered"
STATUS_RETURNING = "returning"
STATUS_PROBLEM = "problem"
STATUS_UNKNOWN = "unknown"

# Mapping der stabilen englische Hermes-"parcelStatus"-Enum (ein Code je
# Tracking-Event) auf die kanonischen Status. Nicht gelistete Codes fallen
# auf STATUS_UNKNOWN zurueck (nie ein falscher Status).
# Die beobachteten Codewerte sind u. a. aus der MIT-lizenzierten Integration
# ha-parcel-integrations/ha-hermes dokumentiert.
PARCEL_STATUS_MAP = {
    "ANNOUNCED": STATUS_REGISTERED,
    "ORDER_INFO_RECEIVED": STATUS_REGISTERED,
    "PREANNOUNCED": STATUS_REGISTERED,
    "PARCELSHOP_DROP_OFF": STATUS_REGISTERED,
    "ATG_OUT_OF_WAREHOUSE": STATUS_REGISTERED,
    "SHIPMENT_PICKED_UP": STATUS_IN_TRANSIT,
    "TAKEN_OVER_BY_HERMES": STATUS_IN_TRANSIT,
    "HANDED_OVER_TO_HERMES": STATUS_IN_TRANSIT,
    "HANDED_OVER": STATUS_IN_TRANSIT,
    "PICKED_UP": STATUS_IN_TRANSIT,
    "PARCELSHOP_COLLECTED_BY_DRIVER": STATUS_IN_TRANSIT,
    "IN_TRANSIT": STATUS_IN_TRANSIT,
    "SORTED": STATUS_IN_TRANSIT,
    "ARRIVED_AT_DEPOT": STATUS_IN_TRANSIT,
    "ARRIVED_AT_DELIVERY_DEPOT": STATUS_IN_TRANSIT,
    "ARRIVED_IN_DESTINATION_REGION": STATUS_IN_TRANSIT,
    "DELIVERY_TOUR_STARTED": STATUS_OUT_FOR_DELIVERY,
    "OUT_FOR_DELIVERY": STATUS_OUT_FOR_DELIVERY,
    "NEXT_STOP": STATUS_OUT_FOR_DELIVERY,
    "DELIVERED_HOMEDELIVERY": STATUS_DELIVERED,
    "DELIVERED_INHOUSE": STATUS_DELIVERED,
    "DELIVERED_NEIGHBOUR": STATUS_DELIVERED,
    "DELIVERED_PARCELSHOP": STATUS_DELIVERED,
    "DELIVERED_PARCELBOX": STATUS_DELIVERED,
    "DELIVERED_MAILBOX": STATUS_DELIVERED,
    "DELIVERED_DROPOFF": STATUS_DELIVERED,
    "DELIVERED": STATUS_DELIVERED,
    "PICKED_UP_BY_RECIPIENT": STATUS_DELIVERED,
    "COLLECTED": STATUS_DELIVERED,
    "PARCELSHOP_ITEMS_FOR_COLLECTION": STATUS_AT_PICKUP_POINT,
    "READY_FOR_COLLECTION": STATUS_AT_PICKUP_POINT,
    "READY_FOR_PICKUP": STATUS_AT_PICKUP_POINT,
    "RETURN_DELIVERED_TO_SENDER": STATUS_RETURNING,
    "RETURN_TO_SENDER": STATUS_RETURNING,
    "RETURN": STATUS_RETURNING,
    "RETOURE_DELIVERED": STATUS_RETURNING,
    "NOT_DELIVERABLE": STATUS_PROBLEM,
    "DELIVERY_FAILED": STATUS_PROBLEM,
    "UNKNOWN_WHEREABOUTS": STATUS_PROBLEM,
}
