from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.typing import ConfigType

from .api import HermesTrackingApi, HermesTrackingApiRateLimiter
from .const import (
    DOMAIN,
    LOGGER,
    CONF_TRACKING_FILE,
    CONF_TRACKING_NUMBERS,
    DEFAULT_TRACKING_FILE,
    CONF_IMAP_HOST,
    CONF_IMAP_PORT,
    CONF_IMAP_USER,
    CONF_IMAP_PASS,
    CONF_IMAP_MAILBOX,
    DEFAULT_IMAP_PORT,
    DEFAULT_IMAP_MAILBOX,
    CONF_MAIL_SCAN_INTERVAL,
    CONF_MAIL_SCAN_ENABLED,
    DEFAULT_MAIL_SCAN_ENABLED,
    DEFAULT_MAIL_SCAN_INTERVAL,
    CONF_ALLOWED_SENDERS,
    DEFAULT_ALLOWED_SENDERS,
    API_RATE_LIMITER_KEY,
)
from .coordinator import HermesTrackingDataUpdateCoordinator

PLATFORMS: list[Platform] = [
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.SWITCH,
]


def _get_rate_limiter(hass: HomeAssistant) -> HermesTrackingApiRateLimiter:
    """Ein Limiter pro HA-Instanz, von allen Eintraegen geteilt (5 s Abstand)."""
    limiter = hass.data.get(API_RATE_LIMITER_KEY)
    if limiter is None:
        limiter = HermesTrackingApiRateLimiter()
        hass.data[API_RATE_LIMITER_KEY] = limiter
    return limiter


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up the Hermes Tracking component."""
    hass.data.setdefault(DOMAIN, {})
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Hermes Tracking from a config entry."""
    session = async_get_clientsession(hass)
    api = HermesTrackingApi(session, rate_limiter=_get_rate_limiter(hass))
    imap_cfg = None
    if entry.data.get(CONF_IMAP_HOST):
        imap_cfg = {
            "IMAP_HOST": entry.data[CONF_IMAP_HOST],
            "IMAP_PORT": entry.data.get(CONF_IMAP_PORT) or DEFAULT_IMAP_PORT,
            "MAIL_USER": entry.data.get(CONF_IMAP_USER) or "",
            "MAIL_PASS": entry.data.get(CONF_IMAP_PASS) or "",
            "MAILBOX": entry.data.get(CONF_IMAP_MAILBOX) or DEFAULT_IMAP_MAILBOX,
        }
    allowed = [
        s.strip()
        for s in (entry.data.get(CONF_ALLOWED_SENDERS) or DEFAULT_ALLOWED_SENDERS).split(",")
        if s.strip()
    ]
    coordinator = HermesTrackingDataUpdateCoordinator(
        hass,
        api,
        entry.data.get(CONF_TRACKING_FILE, DEFAULT_TRACKING_FILE),
        tracking_numbers=entry.data.get(CONF_TRACKING_NUMBERS, []),
        imap_cfg=imap_cfg,
        allowed_senders=allowed,
        mail_scan_interval=entry.data.get(
            CONF_MAIL_SCAN_INTERVAL, DEFAULT_MAIL_SCAN_INTERVAL
        ),
        mail_scan_enabled=entry.data.get(
            CONF_MAIL_SCAN_ENABLED, DEFAULT_MAIL_SCAN_ENABLED
        ),
        entry=entry,
    )

    try:
        await coordinator.async_scan_mailbox()
    except Exception as err:
        LOGGER.warning("Initiale Mailbox-Prüfung fehlgeschlagen: %s", err)

    # Ein fehlgeschlagener erster Refresh soll das Setup nicht blockieren
    try:
        await coordinator.async_config_entry_first_refresh()
    except Exception as err:
        LOGGER.warning("Erstes Hermes-Update fehlgeschlagen, Retry später: %s", err)

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    if imap_cfg:
        entry.async_on_unload(
            async_track_time_interval(
                hass,
                coordinator.async_scheduled_mail_poll,
                coordinator.mail_scan_interval,
            )
        )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    if unload_ok := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        hass.data[DOMAIN].pop(entry.entry_id)
    return unload_ok
