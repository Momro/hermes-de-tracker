import asyncio
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import aiohttp

from .const import (
    API_REQUEST_INTERVAL,
    LOGGER,
    PARCEL_STATUS_MAP,
    STATUS_DELIVERED,
    STATUS_UNKNOWN,
    TRACK_API_URL,
    TRACKING_URL,
)

# Wie das myhermes.de-Tracking-Widget anfragt. Der Endpunkt ist schluessellos
# und antwortet auch auf den User-Agent von Home Assistant, keiner wird gefaelscht.
_REQUEST_HEADERS = {
    "Accept": "application/json",
    "X-Language": "de",
    "Referer": "https://www.myhermes.de/",
}


class HermesTrackingApiError(Exception):
    """Allgemeiner Fehler der Hermes-Abfrage."""


class HermesTrackingRateLimitError(HermesTrackingApiError):
    def __init__(self, message: str, retry_after: Optional[timedelta] = None):
        super().__init__(message)
        self.retry_after = retry_after


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _retry_after(value: Optional[str]) -> Optional[timedelta]:
    try:
        return timedelta(seconds=max(0, int(value)))
    except (TypeError, ValueError):
        return None


class HermesTrackingApiRateLimiter:
    """Serieller Mindestabstand zwischen Requests (eine Instanz pro HA, von
    allen Config-Eintraegen geteilt). Es gibt kein dokumentiertes Tageslimit,
    der Abstand schuetzt nur vor Bursts."""

    def __init__(self):
        self._lock = asyncio.Lock()
        self._last_request: Optional[datetime] = None

    async def async_acquire(self) -> None:
        async with self._lock:
            if self._last_request is not None:
                wait = API_REQUEST_INTERVAL.total_seconds() - (
                    _utcnow() - self._last_request
                ).total_seconds()
                if wait > 0:
                    await asyncio.sleep(wait)
            self._last_request = _utcnow()


def _sender_from_atg(atg: Any) -> Optional[str]:
    """Besteffort: Absendername aus dem 'atg'-Block (Auftraggeber).

    Das Format ist nicht offiziell dokumentiert; bekannte Varianten werden
    defensiv gelesen, alles andere wird ignoriert (dann gibt es keinen
    Absender-Sensor)."""
    if isinstance(atg, str):
        name = atg.strip()
        return name or None
    if not isinstance(atg, dict):
        return None
    for key in ("name", "companyName", "senderName"):
        value = atg.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    for key in ("sender", "consigner", "company", "address"):
        name = _sender_from_atg(atg.get(key))
        if name:
            return name
    return None


def normalize_parcel(number: str, raw: Dict[str, Any]) -> Dict[str, Any]:
    """Normalisiert den Rohdatensatz des Hermes-Endpunkts auf die intern
    verwendete Sendungsform (analog zur DHL-Integration).

    Rohform (beobachtet): {
      "barcode": str,
      "parcelAttributes": {"delivered": bool, "deliveredTimestamp": iso, ...},
      "parcelProgress": [{"timestamp": iso|null, "status": str,
                          "parcelStatus": str, "historyText": str|null}, ...],
      "atg": ..., "forecast": {"deliveryTimeFromUTC": iso,
                               "deliveryTimeToUTC": iso,
                               "pickupReadyFromUTC": iso}, ...
    }
    parcelProgress ist neueste zuerst. Gemappt wird nur der stabile
    'parcelStatus'-Code; 'status' ist ein generischer Bucket (HAPPY/FINISHED)
    und 'historyText' der lokalisierte Anzeigetext."""
    events = []
    progress = raw.get("parcelProgress")
    if isinstance(progress, list):
        for entry in progress:
            if not isinstance(entry, dict):
                continue
            code = str(entry.get("parcelStatus") or "")
            events.append({
                "timestamp": entry.get("timestamp"),
                "statusCode": PARCEL_STATUS_MAP.get(code, STATUS_UNKNOWN),
                "parcelStatus": code or None,
                "description": entry.get("historyText"),
            })

    attributes = raw.get("parcelAttributes")
    if not isinstance(attributes, dict):
        attributes = {}
    latest = events[0] if events else {}
    status_code = latest.get("statusCode") or STATUS_UNKNOWN
    if attributes.get("delivered") is True:
        # Zusaetzliches, robustes Signal fuer den Endzustand
        status_code = STATUS_DELIVERED
    status = {
        "statusCode": status_code,
        "parcelStatus": latest.get("parcelStatus"),
        "description": latest.get("description"),
        "timestamp": latest.get("timestamp") or attributes.get("deliveredTimestamp"),
    }
    if status_code == STATUS_DELIVERED and not status["description"]:
        status["description"] = "Zugestellt"

    frame = {}
    forecast = raw.get("forecast")
    if isinstance(forecast, dict):
        start = forecast.get("deliveryTimeFromUTC") or forecast.get("pickupReadyFromUTC")
        end = forecast.get("deliveryTimeToUTC")
        if isinstance(start, str) and start:
            frame["estimatedFrom"] = start
        if isinstance(end, str) and end:
            frame["estimatedThrough"] = end

    details: Dict[str, Any] = {}
    sender = _sender_from_atg(raw.get("atg"))
    if sender:
        details["sender"] = {"name": sender, "source": "hermes api"}

    return {
        "number": str(raw.get("barcode") or number),
        "status": status,
        "events": events,
        "details": details,
        "estimatedDeliveryTimeFrame": frame,
        "serviceUrl": TRACKING_URL.format(tracking_number=number),
    }


class HermesTrackingApi:
    """Client fuer den schluessellosen Hermes-Tracking-Endpunkt (myhermes.de).

    Keine Authentifizierung: der Endpunkt ist allein ueber die Sendungsnummer
    adressiert. 400/404/leeres Array sind normale "noch keine Daten"-Zustaende
    und liefern None, kein Fehler."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        rate_limiter: Optional[HermesTrackingApiRateLimiter] = None,
    ):
        self._session = session
        self._rate_limiter = rate_limiter or HermesTrackingApiRateLimiter()

    async def async_track(self, tracking_number: str) -> Optional[Dict[str, Any]]:
        """Liefert die normalisierte Sendung oder None, wenn die Nummer
        unbekannt, noch nicht gescannt oder formal ungueltig ist."""
        url = TRACK_API_URL.format(tracking_number=tracking_number)
        try:
            await self._rate_limiter.async_acquire()
            async with self._session.get(
                url,
                headers=_REQUEST_HEADERS,
                timeout=aiohttp.ClientTimeout(total=30),
            ) as resp:
                if resp.status in (400, 404):
                    return None
                if resp.status == 403:
                    raise HermesTrackingApiError(
                        "Hermes API HTTP 403: Zugriff verweigert "
                        "(ggf. blockt die WAF die ausgehende IP/Region)"
                    )
                if resp.status == 429:
                    raise HermesTrackingRateLimitError(
                        "Hermes API-Limit erreicht (HTTP 429)",
                        _retry_after(resp.headers.get("Retry-After")),
                    )
                if resp.status != 200:
                    raise HermesTrackingApiError(
                        f"Hermes API HTTP {resp.status}: {(await resp.text())[:200]}"
                    )
                # content_type=None: Consumer-Endpunkte liefern JSON teils als
                # text/plain aus, aiohttp wuerde das sonst ablehnen.
                data = await resp.json(content_type=None)
        except HermesTrackingApiError:
            raise
        except Exception as err:
            raise HermesTrackingApiError(f"Hermes API Request fehlgeschlagen: {err}") from err

        if not isinstance(data, list):
            raise HermesTrackingApiError("Unerwartete Antwort (kein JSON-Array)")
        if not data:
            return None
        parcel = data[0]
        if not isinstance(parcel, dict):
            raise HermesTrackingApiError(
                "Unerwartete Antwort (Array-Element ist kein Objekt)"
            )
        barcode = str(parcel.get("barcode") or "")
        if barcode.upper() != tracking_number.upper():
            # Exakt-Treffer-Guard: keine fremden Sendungen akzeptieren.
            LOGGER.warning(
                "Kein exakter Treffer fuer %s (Barcode %s ignoriert)",
                tracking_number,
                barcode,
            )
            return None
        return normalize_parcel(tracking_number, parcel)

    async def async_track_all(
        self, tracking_numbers: List[str]
    ) -> Dict[str, Dict[str, Any]]:
        """Trackt alle Nummern. Limit-Fehler werfen durch, Einzelfehler werden geloggt."""
        result: Dict[str, Dict[str, Any]] = {}
        for nr in tracking_numbers:
            try:
                shipment = await self.async_track(nr)
                if shipment is not None:
                    result[nr] = shipment
            except HermesTrackingRateLimitError:
                raise
            except HermesTrackingApiError as err:
                LOGGER.warning("Tracking %s fehlgeschlagen: %s", nr, err)
        return result
