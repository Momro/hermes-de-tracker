import asyncio
import importlib
import importlib.util
import json
import sys
import tempfile
import types
import unittest
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "_hermes_tracking_test"
UNDEFINED = object()


class Field:
    def __init__(self, key, default=UNDEFINED):
        self.key = key
        self.default = default


class Required(Field):
    pass


class Optional(Field):
    pass


class Schema:
    def __init__(self, fields):
        self.fields = fields


class Flow:
    def async_show_form(self, **kwargs):
        return {"type": "form", **kwargs}

    def async_create_entry(self, **kwargs):
        return {"type": "create_entry", **kwargs}


class AbortFlow(Exception):
    pass


class ConfigFlow(Flow):
    existing_unique_ids = set()

    def __init_subclass__(cls, domain=None, **kwargs):
        super().__init_subclass__(**kwargs)

    async def async_set_unique_id(self, unique_id):
        self.unique_id = unique_id

    def _abort_if_unique_id_configured(self):
        if getattr(self, "unique_id", None) in self.existing_unique_ids:
            raise AbortFlow("already_configured")


class OptionsFlow(Flow):
    pass


class DataUpdateCoordinator:
    def __init__(self, hass, logger, name=None, update_interval=None):
        self.hass = hass
        self.name = name
        self.update_interval = update_interval
        self.data = {}
        self._listeners = []

    def async_add_listener(self, listener):
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    async def async_request_refresh(self):
        self.data = await self._async_update_data()
        for listener in list(self._listeners):
            listener()

    async def async_refresh(self):
        await self.async_request_refresh()

    def async_set_updated_data(self, data):
        self.data = data
        for listener in list(self._listeners):
            listener()

    def async_update_listeners(self):
        for listener in list(self._listeners):
            listener()


class CoordinatorEntity:
    def __init__(self, coordinator):
        self.coordinator = coordinator


class ButtonEntity:
    pass


class SwitchEntity:
    pass


class SensorEntity:
    pass


class SensorDeviceClass:
    TIMESTAMP = "timestamp"


class BinarySensorEntity:
    pass


voluptuous = types.ModuleType("voluptuous")
voluptuous.Required = Required
voluptuous.Optional = Optional
voluptuous.Schema = Schema
sys.modules["voluptuous"] = voluptuous

config_entries = types.ModuleType("homeassistant.config_entries")
config_entries.ConfigFlow = ConfigFlow
config_entries.OptionsFlow = OptionsFlow
config_entries.ConfigEntry = type("ConfigEntry", (), {})
core = types.ModuleType("homeassistant.core")
core.callback = lambda function: function
core.HomeAssistant = object
homeassistant = types.ModuleType("homeassistant")
homeassistant.config_entries = config_entries
helpers = types.ModuleType("homeassistant.helpers")
update_coordinator = types.ModuleType("homeassistant.helpers.update_coordinator")
update_coordinator.DataUpdateCoordinator = DataUpdateCoordinator
update_coordinator.CoordinatorEntity = CoordinatorEntity
update_coordinator.UpdateFailed = type("UpdateFailed", (Exception,), {})
exceptions = types.ModuleType("homeassistant.exceptions")
exceptions.HomeAssistantError = type("HomeAssistantError", (Exception,), {})
event = types.ModuleType("homeassistant.helpers.event")
event.async_track_time_interval = Mock()
entity_platform = types.ModuleType("homeassistant.helpers.entity_platform")
entity_platform.AddEntitiesCallback = object
device_registry = types.ModuleType("homeassistant.helpers.device_registry")
device_registry.async_get = Mock()
entity_registry = types.ModuleType("homeassistant.helpers.entity_registry")
entity_registry.async_get = Mock()
entity_registry.async_entries_for_config_entry = Mock()
helpers.device_registry = device_registry
helpers.entity_registry = entity_registry
components = types.ModuleType("homeassistant.components")
button_component = types.ModuleType("homeassistant.components.button")
button_component.ButtonEntity = ButtonEntity
switch_component = types.ModuleType("homeassistant.components.switch")
switch_component.SwitchEntity = SwitchEntity
sensor_component = types.ModuleType("homeassistant.components.sensor")
sensor_component.SensorEntity = SensorEntity
sensor_component.SensorDeviceClass = SensorDeviceClass
binary_sensor_component = types.ModuleType("homeassistant.components.binary_sensor")
binary_sensor_component.BinarySensorEntity = BinarySensorEntity
ha_const = types.ModuleType("homeassistant.const")
ha_const.Platform = type("Platform", (), {
    "SENSOR": "sensor",
    "BINARY_SENSOR": "binary_sensor",
    "BUTTON": "button",
    "SWITCH": "switch",
})
aiohttp_client = types.ModuleType("homeassistant.helpers.aiohttp_client")
aiohttp_client.async_get_clientsession = Mock(return_value=object())
ha_typing = types.ModuleType("homeassistant.helpers.typing")
ha_typing.ConfigType = dict
selector = types.ModuleType("homeassistant.helpers.selector")


class TextSelector:
    def __init__(self, config=None):
        self.config = config


class TextSelectorConfig:
    def __init__(self, **kwargs):
        self.kwargs = kwargs


class TextSelectorType:
    TEXT = "text"
    PASSWORD = "password"


selector.TextSelector = TextSelector
selector.TextSelectorConfig = TextSelectorConfig
selector.TextSelectorType = TextSelectorType


class SelectSelector:
    def __init__(self, config=None):
        self.config = config


class SelectSelectorConfig:
    def __init__(self, **kwargs):
        self.kwargs = kwargs


class SelectSelectorMode:
    LIST = "list"
    DROPDOWN = "dropdown"


selector.SelectSelector = SelectSelector
selector.SelectSelectorConfig = SelectSelectorConfig
selector.SelectSelectorMode = SelectSelectorMode
helpers.selector = selector

aiohttp = types.ModuleType("aiohttp")
aiohttp.ClientSession = object


class ClientTimeout:
    def __init__(self, total):
        self.total = total


aiohttp.ClientTimeout = ClientTimeout
sys.modules["aiohttp"] = aiohttp

util = types.ModuleType("homeassistant.util")
dt_util = types.ModuleType("homeassistant.util.dt")


def _parse_datetime(value):
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


dt_util.parse_datetime = _parse_datetime
dt_util.get_default_time_zone = lambda: timezone.utc
dt_util.as_local = lambda value: value.astimezone(timezone.utc)
util.dt = dt_util
homeassistant.util = util

sys.modules.update({
    "homeassistant": homeassistant,
    "homeassistant.config_entries": config_entries,
    "homeassistant.core": core,
    "homeassistant.const": ha_const,
    "homeassistant.exceptions": exceptions,
    "homeassistant.helpers": helpers,
    "homeassistant.helpers.aiohttp_client": aiohttp_client,
    "homeassistant.helpers.typing": ha_typing,
    "homeassistant.helpers.selector": selector,
    "homeassistant.util": util,
    "homeassistant.util.dt": dt_util,
    "homeassistant.helpers.event": event,
    "homeassistant.helpers.entity_platform": entity_platform,
    "homeassistant.helpers.device_registry": device_registry,
    "homeassistant.helpers.entity_registry": entity_registry,
    "homeassistant.helpers.update_coordinator": update_coordinator,
    "homeassistant.components": components,
    "homeassistant.components.button": button_component,
    "homeassistant.components.switch": switch_component,
    "homeassistant.components.sensor": sensor_component,
    "homeassistant.components.binary_sensor": binary_sensor_component,
})

package = types.ModuleType(PACKAGE)
package.__path__ = [str(ROOT)]
sys.modules[PACKAGE] = package
const = importlib.import_module(f"{PACKAGE}.const")
mailscan = importlib.import_module(f"{PACKAGE}.mailscan")
api = importlib.import_module(f"{PACKAGE}.api")
config_flow = importlib.import_module(f"{PACKAGE}.config_flow")
coordinator = importlib.import_module(f"{PACKAGE}.coordinator")
entity_helpers = importlib.import_module(f"{PACKAGE}.entity_helpers")
delivery_window = importlib.import_module(f"{PACKAGE}.delivery_window")
sensor = importlib.import_module(f"{PACKAGE}.sensor")
binary_sensor = importlib.import_module(f"{PACKAGE}.binary_sensor")
button = importlib.import_module(f"{PACKAGE}.button")
switch_platform = importlib.import_module(f"{PACKAGE}.switch")
setup_spec = importlib.util.spec_from_file_location(PACKAGE, ROOT / "__init__.py")
setup = importlib.util.module_from_spec(setup_spec)
sys.modules[PACKAGE] = setup
setup_spec.loader.exec_module(setup)

NUMBER = "12345678901234"
H_NUMBER = "H1003660779926301068"

RAW_PARCEL = {
    "barcode": H_NUMBER,
    "parcelAttributes": {"delivered": False},
    "parcelProgress": [
        {
            "timestamp": "2026-12-22T08:15:00+00:00",
            "status": "HAPPY",
            "parcelStatus": "DELIVERY_TOUR_STARTED",
            "historyText": "Die Sendung ist im Zustellfahrzeug",
        },
        {
            "timestamp": "2026-12-22T06:00:00+00:00",
            "status": "HAPPY",
            "parcelStatus": "SORTED",
            "historyText": "Die Sendung wurde im Verteilzentrum bearbeitet",
        },
        {
            "timestamp": "2026-12-21T18:30:00+00:00",
            "status": "HAPPY",
            "parcelStatus": "TAKEN_OVER_BY_HERMES",
            "historyText": "Die Sendung wurde von Hermes übernommen",
        },
    ],
    "atg": {"name": "Beispiel Shop GmbH"},
    "forecast": {
        "deliveryTimeFromUTC": "2026-12-22T12:00:00+00:00",
        "deliveryTimeToUTC": "2026-12-22T16:00:00+00:00",
    },
}


class ExtractTrackingNumbersTests(unittest.TestCase):
    def test_tracking_link_fragment(self):
        body = (
            'Sendung verfolgen: <a href="https://www.myhermes.de/empfangen/'
            f'sendungsverfolgung/sendungsinformation#{H_NUMBER}">Track</a>'
        )
        self.assertEqual(
            mailscan.extract_tracking_numbers("Sendungsinformation", body),
            [H_NUMBER],
        )

    def test_tracking_link_suche_param(self):
        body = f"https://www.myhermes.de/empfangen/sendungsverfolgung/?suche={NUMBER}"
        self.assertEqual(mailscan.extract_tracking_numbers("", body), [NUMBER])

    def test_sendungsnummer_label(self):
        found = mailscan.extract_tracking_numbers(
            "Sendungsinformation", f"Sendungsnummer: {NUMBER}"
        )
        self.assertEqual(found, [NUMBER])

    def test_html_label_with_tags_between_label_and_number(self):
        html = f"<td>Sendungsnummer(n):</td><td>{NUMBER}</td>"
        found = mailscan.extract_tracking_numbers("Einlieferungsbeleg", html)
        self.assertIn(NUMBER, found)

    def test_h_number_in_text(self):
        found = mailscan.extract_tracking_numbers(
            "", f"Deine Sendungsnummer {H_NUMBER} ist unterwegs"
        )
        self.assertIn(H_NUMBER, found)

    def test_lowercase_h_is_normalized(self):
        found = mailscan.extract_tracking_numbers("", f"nummer {H_NUMBER.lower()}")
        self.assertEqual(found, [H_NUMBER])

    def test_fourteen_digit_fallback(self):
        found = mailscan.extract_tracking_numbers(
            "", f"Ihre Sendung {NUMBER} wurde zugestellt."
        )
        self.assertEqual(found, [NUMBER])

    def test_subject_is_scanned(self):
        found = mailscan.extract_tracking_numbers(f"Sendungsnummer: {NUMBER}", "")
        self.assertEqual(found, [NUMBER])

    def test_short_number_is_rejected(self):
        self.assertEqual(
            mailscan.extract_tracking_numbers("", "Sendungsnummer: 12345"), []
        )

    def test_too_long_number_is_rejected(self):
        self.assertEqual(
            mailscan.extract_tracking_numbers(
                "", "Sendungsnummer: 123456789012345678901"
            ),
            [],
        )

    def test_customer_number_is_no_false_positive(self):
        self.assertEqual(
            mailscan.extract_tracking_numbers("", "Kundennummer: 987654321"), []
        )

    def test_deduplicates_same_number_from_link_and_label(self):
        body = (
            f"Sendungsnummer: {NUMBER}\n"
            f"https://www.myhermes.de/empfangen/sendungsverfolgung/"
            f"sendungsinformation#{NUMBER}"
        )
        self.assertEqual(mailscan.extract_tracking_numbers("", body), [NUMBER])


class AllowlistTests(unittest.TestCase):
    def test_domain_allowlist_matches_subaddresses(self):
        self.assertTrue(
            mailscan.is_hermes_mail(
                "Hermes <noreply@myhermes.de>", "x", ["@myhermes.de"]
            )
        )

    def test_exact_address_allowlist(self):
        self.assertTrue(
            mailscan.is_hermes_mail(
                "noreply@myhermes.de", "x", ["noreply@myhermes.de"]
            )
        )
        self.assertFalse(
            mailscan.is_hermes_mail(
                "other@myhermes.de", "x", ["noreply@myhermes.de"]
            )
        )

    def test_spoofed_sender_is_rejected(self):
        self.assertFalse(
            mailscan.is_hermes_mail(
                "Hermes <spam@evil.example.org>", "Sendung", ["@myhermes.de"]
            )
        )

    def test_heuristic_fallback_without_allowlist(self):
        self.assertTrue(mailscan.is_hermes_mail("noreply@myhermes.de", "x"))
        self.assertFalse(mailscan.is_hermes_mail("info@shop.example", "Bestellung"))


class PartyMetadataTests(unittest.TestCase):
    def test_guten_tag_greeting(self):
        metadata = mailscan.extract_party_metadata(
            "Guten Tag Max Mustermann,\nIhre Sendung ist unterwegs"
        )
        self.assertEqual(metadata["receiver"]["name"], "Max Mustermann")
        self.assertNotIn("sender", metadata)

    def test_hallo_greeting_and_sender_phrase(self):
        metadata = mailscan.extract_party_metadata(
            "Hallo Erika Beispiel,\nIhre Beispiel Shop GmbH Sendung ist unterwegs"
        )
        self.assertEqual(metadata["sender"]["name"], "Beispiel Shop GmbH")
        self.assertEqual(metadata["receiver"]["name"], "Erika Beispiel")

    def test_html_style_is_ignored(self):
        html = (
            "<style>Hallo Falsche Person,</style>"
            "<p>Guten Tag Max Mustermann,</p>"
        )
        metadata = mailscan.extract_party_metadata(html)
        self.assertEqual(metadata["receiver"]["name"], "Max Mustermann")

    def test_no_pattern_returns_empty_metadata(self):
        self.assertEqual(
            mailscan.extract_party_metadata("Ihre Sendung ist unterwegs"), {}
        )

    def test_email_address_in_greeting_is_rejected(self):
        self.assertEqual(mailscan.extract_party_metadata("Hallo max@example.org,"), {})


class FakeIMAP:
    def __init__(self, select_results, list_lines=None):
        self.select_results = select_results
        self.list_lines = list_lines or []
        self.select_calls = []
        self.searched = False
        self.stored = []

    def login(self, user, password):
        return "OK", []

    def select(self, name):
        self.select_calls.append(name)
        return self.select_results.get(name, ("NO", [b"unknown folder"]))

    def list(self):
        return "OK", self.list_lines

    def search(self, charset, *criteria):
        self.searched = True
        return "OK", [b""]

    def store(self, mid, flags, value):
        self.stored.append(mid)
        return "OK", []

    def logout(self):
        return "OK", []


class FakeIMAPWithMail(FakeIMAP):
    def __init__(self, message_bytes):
        super().__init__({"INBOX": ("OK", [b"1"])})
        self.message_bytes = message_bytes

    def search(self, charset, *criteria):
        self.searched = True
        return "OK", [b"1"]

    def fetch(self, mid, query):
        return "OK", [(b"1", self.message_bytes)]


IMAP_CFG = {
    "IMAP_HOST": "imap.example.org",
    "IMAP_PORT": 993,
    "MAIL_USER": "user",
    "MAIL_PASS": "pass",
    "MAILBOX": "INBOX",
}


class MailscanSelectTests(unittest.TestCase):
    def test_direct_select_works(self):
        mail = FakeIMAP({"INBOX": ("OK", [b"0"])})
        mailscan._select_mailbox(mail, "INBOX")
        self.assertEqual(mail.select_calls, ["INBOX"])

    def test_fallback_to_inbox_subfolder(self):
        mail = FakeIMAP({"INBOX/Hermes": ("OK", [b"3"])})
        mailscan._select_mailbox(mail, "Hermes")
        self.assertEqual(mail.select_calls, ["Hermes", "INBOX/Hermes"])

    def test_failed_select_lists_available_folders(self):
        mail = FakeIMAP(
            {},
            list_lines=[
                b'(\\HasNoChildren) "/" "INBOX"',
                b'(\\HasNoChildren) "/" "INBOX/Hermes"',
            ],
        )
        with self.assertRaises(RuntimeError) as ctx:
            mailscan._select_mailbox(mail, "Hermes")
        message = str(ctx.exception)
        self.assertIn("Postfach 'Hermes'", message)
        self.assertIn("INBOX/Hermes", message)


class FetchShipmentsTests(unittest.TestCase):
    def fetch(self, msg, allowed_senders=None):
        mail = FakeIMAPWithMail(msg.as_bytes())
        with patch.object(
            mailscan,
            "imaplib",
            types.SimpleNamespace(IMAP4_SSL=Mock(return_value=mail)),
        ):
            shipments = mailscan.fetch_new_shipments(
                IMAP_CFG, allowed_senders=allowed_senders
            )
        return shipments, mail

    def make_msg(self, from_addr="Hermes <noreply@myhermes.de>"):
        msg = EmailMessage()
        msg["Subject"] = "Ihre Hermes Sendungsinformation"
        msg["From"] = from_addr
        msg.set_content(f"Guten Tag Max Mustermann,\nSendungsnummer: {NUMBER}")
        msg.add_alternative(
            "<p>Guten Tag Max Mustermann,</p>"
            f'<a href="https://www.myhermes.de/empfangen/sendungsverfolgung/'
            f'sendungsinformation#{NUMBER}">Track</a>',
            subtype="html",
        )
        return msg

    def test_html_mail_yields_number_and_metadata(self):
        shipments, mail = self.fetch(self.make_msg(), ["@myhermes.de"])
        self.assertEqual(shipments, [{
            "number": NUMBER,
            "receiver": {"name": "Max Mustermann", "source": "imap mailwatch"},
        }])
        self.assertTrue(mail.searched)
        self.assertTrue(mail.stored)

    def test_non_allowed_sender_is_skipped(self):
        shipments, _mail = self.fetch(
            self.make_msg(from_addr="Spam <spam@evil.example.org>"),
            ["@myhermes.de"],
        )
        self.assertEqual(shipments, [])

    def test_fetch_new_numbers_wrapper(self):
        with patch.object(
            mailscan,
            "fetch_new_shipments",
            return_value=[{"number": NUMBER}],
        ):
            self.assertEqual(mailscan.fetch_new_numbers(IMAP_CFG), [NUMBER])


class MergeIntoJsonTests(unittest.TestCase):
    def test_merge_counts_and_stores_parties(self):
        with tempfile.TemporaryDirectory() as directory:
            tracking_file = Path(directory) / "tracking.json"
            item = {
                "number": NUMBER,
                "sender": {"name": "**Beispiel Shop GmbH**", "source": "imap mailwatch", "extra": "discard"},
                "receiver": {"name": "Max Mustermann", "source": "imap mailwatch"},
                "body": "discard",
            }
            self.assertEqual(mailscan.merge_into_json(str(tracking_file), [NUMBER]), 1)
            self.assertEqual(mailscan.merge_into_json(str(tracking_file), [item]), 1)
            self.assertEqual(mailscan.merge_into_json(str(tracking_file), [item]), 0)

            stored = json.loads(tracking_file.read_text(encoding="utf-8"))
            entry = stored["shipments"][NUMBER]
            self.assertEqual(entry["sender"], {
                "name": "Beispiel Shop GmbH",
                "source": "imap mailwatch",
            })
            self.assertEqual(entry["receiver"], item["receiver"])
            self.assertNotIn("number", entry)
            self.assertNotIn("body", entry)


class NormalizeParcelTests(unittest.TestCase):
    def test_full_parcel_is_normalized(self):
        result = api.normalize_parcel(H_NUMBER, RAW_PARCEL)
        self.assertEqual(result["number"], H_NUMBER)
        self.assertEqual(result["status"]["statusCode"], "out_for_delivery")
        self.assertEqual(result["status"]["parcelStatus"], "DELIVERY_TOUR_STARTED")
        self.assertEqual(
            result["status"]["description"], "Die Sendung ist im Zustellfahrzeug"
        )
        self.assertEqual(result["status"]["timestamp"], "2026-12-22T08:15:00+00:00")
        self.assertEqual(len(result["events"]), 3)
        self.assertEqual(result["events"][1]["statusCode"], "in_transit")
        self.assertEqual(result["events"][2]["statusCode"], "in_transit")
        self.assertEqual(
            result["details"]["sender"],
            {"name": "Beispiel Shop GmbH", "source": "hermes api"},
        )
        frame = result["estimatedDeliveryTimeFrame"]
        self.assertEqual(frame["estimatedFrom"], "2026-12-22T12:00:00+00:00")
        self.assertEqual(frame["estimatedThrough"], "2026-12-22T16:00:00+00:00")
        self.assertIn(H_NUMBER, result["serviceUrl"])

    def test_unknown_parcel_status_maps_to_unknown(self):
        raw = {
            "barcode": NUMBER,
            "parcelProgress": [
                {"timestamp": None, "parcelStatus": "SOME_NEW_CODE", "historyText": "Neu"}
            ],
        }
        result = api.normalize_parcel(NUMBER, raw)
        self.assertEqual(result["status"]["statusCode"], "unknown")
        self.assertEqual(result["status"]["description"], "Neu")

    def test_delivered_flag_without_events(self):
        raw = {
            "barcode": NUMBER,
            "parcelAttributes": {
                "delivered": True,
                "deliveredTimestamp": "2026-12-22T09:00:00+00:00",
            },
        }
        result = api.normalize_parcel(NUMBER, raw)
        self.assertEqual(result["status"]["statusCode"], "delivered")
        self.assertEqual(result["status"]["description"], "Zugestellt")
        self.assertEqual(result["status"]["timestamp"], "2026-12-22T09:00:00+00:00")

    def test_pickup_ready_window(self):
        raw = {
            "barcode": NUMBER,
            "forecast": {"pickupReadyFromUTC": "2026-12-23T10:00:00+00:00"},
        }
        result = api.normalize_parcel(NUMBER, raw)
        frame = result["estimatedDeliveryTimeFrame"]
        self.assertEqual(frame["estimatedFrom"], "2026-12-23T10:00:00+00:00")
        self.assertNotIn("estimatedThrough", frame)

    def test_sender_variants(self):
        self.assertEqual(
            api.normalize_parcel(NUMBER, {"barcode": NUMBER, "atg": "Max Versand"})[
                "details"
            ]["sender"]["name"],
            "Max Versand",
        )
        self.assertEqual(
            api.normalize_parcel(
                NUMBER, {"barcode": NUMBER, "atg": {"sender": {"name": "Shop GmbH"}}}
            )["details"]["sender"]["name"],
            "Shop GmbH",
        )
        self.assertEqual(
            api.normalize_parcel(NUMBER, {"barcode": NUMBER})["details"], {}
        )

    def test_no_progress_and_no_forecast(self):
        result = api.normalize_parcel(NUMBER, {"barcode": NUMBER})
        self.assertEqual(result["status"]["statusCode"], "unknown")
        self.assertEqual(result["events"], [])
        self.assertEqual(result["estimatedDeliveryTimeFrame"], {})


class FakeResponse:
    def __init__(self, status, payload=None, headers=None, text=""):
        self.status = status
        self.payload = payload
        self.headers = headers or {}
        self._text = text

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return None

    async def json(self, content_type=None):
        return self.payload

    async def text(self):
        return self._text


class FakeSession:
    def __init__(self, *responses):
        self._responses = list(responses)
        self.calls = []

    def get(self, url, headers=None, timeout=None):
        self.calls.append(url)
        return self._responses.pop(0)


class ApiTests(unittest.IsolatedAsyncioTestCase):
    def make_api(self, *responses):
        session = FakeSession(*responses)
        return api.HermesTrackingApi(
            session, rate_limiter=api.HermesTrackingApiRateLimiter()
        ), session

    async def test_200_returns_normalized_parcel(self):
        client, session = self.make_api(FakeResponse(200, [RAW_PARCEL]))
        result = await client.async_track(H_NUMBER)
        self.assertIsNotNone(result)
        self.assertEqual(result["status"]["statusCode"], "out_for_delivery")
        self.assertIn(H_NUMBER, session.calls[0])

    async def test_barcode_mismatch_returns_none(self):
        raw = dict(RAW_PARCEL, barcode="99999999999999")
        client, _ = self.make_api(FakeResponse(200, [raw]))
        self.assertIsNone(await client.async_track(H_NUMBER))

    async def test_barcode_match_is_case_insensitive(self):
        client, _ = self.make_api(FakeResponse(200, [RAW_PARCEL]))
        result = await client.async_track(H_NUMBER.lower())
        self.assertIsNotNone(result)

    async def test_404_and_400_and_empty_array_return_none(self):
        for response in (
            FakeResponse(404),
            FakeResponse(400),
            FakeResponse(200, []),
        ):
            client, _ = self.make_api(response)
            self.assertIsNone(await client.async_track(NUMBER))

    async def test_403_raises_api_error(self):
        client, _ = self.make_api(FakeResponse(403))
        with self.assertRaises(api.HermesTrackingApiError) as ctx:
            await client.async_track(NUMBER)
        self.assertIn("403", str(ctx.exception))

    async def test_429_raises_rate_limit_error_with_retry_after(self):
        client, _ = self.make_api(
            FakeResponse(429, headers={"Retry-After": "120"})
        )
        with self.assertRaises(api.HermesTrackingRateLimitError) as ctx:
            await client.async_track(NUMBER)
        self.assertEqual(ctx.exception.retry_after, timedelta(seconds=120))

    async def test_500_raises_api_error(self):
        client, _ = self.make_api(FakeResponse(500, text="boom"))
        with self.assertRaises(api.HermesTrackingApiError) as ctx:
            await client.async_track(NUMBER)
        self.assertIn("500", str(ctx.exception))

    async def test_non_list_payload_raises(self):
        client, _ = self.make_api(FakeResponse(200, {"foo": 1}))
        with self.assertRaises(api.HermesTrackingApiError):
            await client.async_track(NUMBER)

    async def test_track_all_skips_unknown_and_keeps_found(self):
        client, _ = self.make_api(FakeResponse(404), FakeResponse(200, [RAW_PARCEL]))
        result = await client.async_track_all([NUMBER, H_NUMBER])
        self.assertEqual(list(result), [H_NUMBER])

    async def test_track_all_propagates_rate_limit(self):
        client, _ = self.make_api(FakeResponse(429))
        with self.assertRaises(api.HermesTrackingRateLimitError):
            await client.async_track_all([NUMBER])


class RateLimiterTests(unittest.IsolatedAsyncioTestCase):
    async def test_requests_are_spaced_by_five_seconds(self):
        limiter = api.HermesTrackingApiRateLimiter()
        now = datetime(2026, 12, 22, 14, 0, tzinfo=timezone.utc)
        limiter._last_request = now - timedelta(seconds=2)
        with patch.object(api, "_utcnow", return_value=now), patch.object(
            api.asyncio, "sleep", new=AsyncMock()
        ) as sleep:
            await limiter.async_acquire()
        sleep.assert_awaited_once()
        wait = sleep.await_args.args[0]
        self.assertAlmostEqual(wait, 3.0, places=1)

    async def test_first_request_does_not_wait(self):
        limiter = api.HermesTrackingApiRateLimiter()
        with patch.object(api.asyncio, "sleep", new=AsyncMock()) as sleep:
            await limiter.async_acquire()
        sleep.assert_not_awaited()


class TrackingNumberInputTests(unittest.TestCase):
    def test_normalizes_and_deduplicates_numbers(self):
        self.assertEqual(
            config_flow._tracking_numbers(" 123, 456,123, , 789 "),
            ["123", "456", "789"],
        )
        self.assertEqual(config_flow._tracking_numbers(""), [])

    def test_schema_has_no_api_key_field(self):
        fields = {field.key for field in config_flow._config_schema().fields}
        self.assertNotIn("api_key", fields)
        self.assertIn(const.CONF_TRACKING_FILE, fields)
        self.assertIn(const.CONF_IMAP_HOST, fields)
        self.assertIn(const.CONF_ALLOWED_SENDERS, fields)

    def test_defaults(self):
        data = config_flow._data_from_input({}, {})
        self.assertEqual(data[const.CONF_TRACKING_FILE], const.DEFAULT_TRACKING_FILE)
        self.assertEqual(data[const.CONF_MAIL_SCAN_INTERVAL], 15)
        self.assertTrue(data[const.CONF_MAIL_SCAN_ENABLED])
        self.assertEqual(
            data[const.CONF_ALLOWED_SENDERS], const.DEFAULT_ALLOWED_SENDERS
        )
        self.assertIsNone(config_flow._validation_error(data))

    def test_options_input_preserves_imap_password(self):
        current = {
            const.CONF_IMAP_HOST: "imap.example.org",
            const.CONF_IMAP_PORT: 993,
            const.CONF_IMAP_USER: "user",
            const.CONF_IMAP_PASS: "old-password",
            const.CONF_IMAP_MAILBOX: "INBOX",
            const.CONF_MAIL_SCAN_ENABLED: False,
        }
        data = config_flow._data_from_input({
            const.CONF_TRACKING_FILE: "/config/tracking.json",
            const.CONF_TRACKING_NUMBERS: "123, 456",
            const.CONF_IMAP_HOST: "imap.example.org",
            const.CONF_IMAP_PORT: 993,
            const.CONF_IMAP_USER: "user",
            const.CONF_IMAP_PASS: "",
            const.CONF_IMAP_MAILBOX: "INBOX",
        }, current)
        self.assertEqual(data[const.CONF_IMAP_PASS], "old-password")
        self.assertEqual(data[const.CONF_TRACKING_NUMBERS], ["123", "456"])
        self.assertFalse(data[const.CONF_MAIL_SCAN_ENABLED])

    def test_empty_imap_host_removes_mailbox_configuration(self):
        current = {
            const.CONF_IMAP_HOST: "imap.example.org",
            const.CONF_IMAP_PORT: 993,
            const.CONF_IMAP_USER: "user",
            const.CONF_IMAP_PASS: "password",
            const.CONF_IMAP_MAILBOX: "INBOX",
        }
        data = config_flow._data_from_input({const.CONF_IMAP_HOST: ""}, current)
        for key in const.IMAP_CONF_KEYS:
            self.assertNotIn(key, data)

    def test_validation_errors(self):
        self.assertEqual(
            config_flow._validation_error({
                const.CONF_IMAP_HOST: "imap.example.org",
                const.CONF_IMAP_USER: "user",
                const.CONF_IMAP_PASS: "",
            }),
            "imap_incomplete",
        )
        data = config_flow._data_from_input({const.CONF_MAIL_SCAN_INTERVAL: "2"}, {})
        self.assertEqual(
            config_flow._validation_error(data), "invalid_mail_scan_interval"
        )


class ConfigFlowTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        ConfigFlow.existing_unique_ids = set()

    def tearDown(self):
        ConfigFlow.existing_unique_ids = set()

    def make_input(self, overrides=None):
        user_input = {
            const.CONF_TRACKING_FILE: "/config/tracking.json",
            const.CONF_TRACKING_NUMBERS: "",
            const.CONF_ALLOWED_SENDERS: "@myhermes.de",
            const.CONF_IMAP_HOST: "imap.example.org",
            const.CONF_IMAP_PORT: 993,
            const.CONF_IMAP_USER: "User",
            const.CONF_IMAP_PASS: "password",
            const.CONF_IMAP_MAILBOX: "INBOX",
            const.CONF_MAIL_SCAN_INTERVAL: 15,
        }
        user_input.update(overrides or {})
        return user_input

    async def test_first_entry_uses_mailbox_unique_id_and_title(self):
        flow = config_flow.HermesTrackingConfigFlow()
        result = await flow.async_step_user(self.make_input())
        self.assertEqual(result["type"], "create_entry")
        self.assertEqual(flow.unique_id, "user@imap.example.org/INBOX")
        self.assertEqual(result["title"], "Hermes Tracking (user@imap.example.org)")

    async def test_same_mailbox_twice_aborts(self):
        ConfigFlow.existing_unique_ids = {"user@imap.example.org/INBOX"}
        flow = config_flow.HermesTrackingConfigFlow()
        with self.assertRaises(AbortFlow):
            await flow.async_step_user(self.make_input())

    async def test_entry_without_imap_has_no_unique_id(self):
        flow = config_flow.HermesTrackingConfigFlow()
        result = await flow.async_step_user(self.make_input({
            const.CONF_IMAP_HOST: "",
            const.CONF_IMAP_USER: "",
            const.CONF_IMAP_PASS: "",
        }))
        self.assertEqual(result["type"], "create_entry")
        self.assertEqual(result["title"], "Hermes Tracking")
        self.assertIsNone(getattr(flow, "unique_id", None))

    async def test_title_includes_non_default_mailbox(self):
        flow = config_flow.HermesTrackingConfigFlow()
        result = await flow.async_step_user(self.make_input({
            const.CONF_IMAP_MAILBOX: "Hermes",
        }))
        self.assertEqual(flow.unique_id, "user@imap.example.org/Hermes")
        self.assertEqual(result["title"], "Hermes Tracking (user@imap.example.org/Hermes)")

    async def test_invalid_interval_shows_error(self):
        flow = config_flow.HermesTrackingConfigFlow()
        result = await flow.async_step_user(self.make_input({
            const.CONF_MAIL_SCAN_INTERVAL: "2",
        }))
        self.assertEqual(result["type"], "form")
        self.assertEqual(result["errors"], {"base": "invalid_mail_scan_interval"})


class OptionsFlowTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.entry = types.SimpleNamespace(
            entry_id="entry-id",
            unique_id="user@imap.example.org/INBOX",
            data={
                const.CONF_TRACKING_FILE: "/config/tracking.json",
                const.CONF_TRACKING_NUMBERS: ["123"],
                const.CONF_ALLOWED_SENDERS: "@myhermes.de",
                const.CONF_IMAP_HOST: "imap.example.org",
                const.CONF_IMAP_PORT: 993,
                const.CONF_IMAP_USER: "user",
                const.CONF_IMAP_PASS: "old-password",
                const.CONF_IMAP_MAILBOX: "INBOX",
            },
        )
        self.flow = config_flow.HermesTrackingOptionsFlow(self.entry)
        self.manager = types.SimpleNamespace(
            async_update_entry=Mock(),
            async_reload=AsyncMock(),
            async_entries=Mock(return_value=[self.entry]),
        )
        self.flow.hass = types.SimpleNamespace(config_entries=self.manager)

    def make_input(self, overrides=None):
        user_input = {
            const.CONF_TRACKING_FILE: "/config/tracking.json",
            const.CONF_TRACKING_NUMBERS: "123",
            const.CONF_ALLOWED_SENDERS: "@myhermes.de",
            const.CONF_IMAP_HOST: "imap.example.org",
            const.CONF_IMAP_PORT: 993,
            const.CONF_IMAP_USER: "user",
            const.CONF_IMAP_PASS: "",
            const.CONF_IMAP_MAILBOX: "INBOX",
        }
        user_input.update(overrides or {})
        return user_input

    async def test_form_does_not_expose_secrets(self):
        result = await self.flow.async_step_init()
        fields = {field.key: field for field in result["data_schema"].fields}
        self.assertIs(fields[const.CONF_IMAP_PASS].default, UNDEFINED)
        self.assertEqual(fields[const.CONF_TRACKING_NUMBERS].default, "123")
        self.assertEqual(fields[const.CONF_MAIL_SCAN_INTERVAL].default, "15")

    async def test_save_updates_entry_and_reloads(self):
        result = await self.flow.async_step_init(self.make_input({
            const.CONF_TRACKING_NUMBERS: "123, 456, 123",
        }))
        data = self.manager.async_update_entry.call_args.kwargs["data"]
        self.assertEqual(data[const.CONF_IMAP_PASS], "old-password")
        self.assertEqual(data[const.CONF_TRACKING_NUMBERS], ["123", "456"])
        self.assertEqual(
            self.manager.async_update_entry.call_args.kwargs["unique_id"],
            "user@imap.example.org/INBOX",
        )
        self.manager.async_reload.assert_awaited_once_with("entry-id")
        self.assertEqual(result["type"], "create_entry")

    async def test_duplicate_mailbox_shows_error(self):
        other = types.SimpleNamespace(
            entry_id="other-entry",
            unique_id="user@imap.example.org/INBOX",
        )
        self.manager.async_entries.return_value = [self.entry, other]
        self.entry.unique_id = "old@imap.example.org/INBOX"
        result = await self.flow.async_step_init(self.make_input())
        self.assertEqual(result["type"], "form")
        self.assertEqual(result["errors"], {"base": "already_configured"})
        self.manager.async_update_entry.assert_not_called()

    async def test_disabling_imap_clears_unique_id(self):
        result = await self.flow.async_step_init(self.make_input({
            const.CONF_IMAP_HOST: "",
        }))
        self.assertEqual(result["type"], "create_entry")
        self.assertIsNone(self.manager.async_update_entry.call_args.kwargs["unique_id"])


class CoordinatorReadTests(unittest.TestCase):
    def make_coordinator(self, numbers, tracking_file):
        instance = object.__new__(coordinator.HermesTrackingDataUpdateCoordinator)
        instance._tracking_numbers = numbers
        instance.tracking_file = str(tracking_file)
        return instance

    def test_merges_manual_and_file_numbers_without_duplicates(self):
        with tempfile.TemporaryDirectory() as directory:
            tracking_file = Path(directory) / "tracking.json"
            tracking_file.write_text(json.dumps({
                "shipments": {"456": {}, "789": {}},
            }), encoding="utf-8")
            instance = self.make_coordinator(["123", "456"], tracking_file)
            self.assertEqual(
                instance._read_tracking_numbers(),
                ["123", "456", "789"],
            )

    def test_manual_numbers_work_without_tracking_file(self):
        with tempfile.TemporaryDirectory() as directory:
            instance = self.make_coordinator(
                ["123"], Path(directory) / "missing.json"
            )
            self.assertEqual(instance._read_tracking_numbers(), ["123"])

    def test_missing_tracking_file_is_created_empty(self):
        with tempfile.TemporaryDirectory() as directory:
            tracking_file = Path(directory) / "new.json"
            instance = self.make_coordinator([], tracking_file)
            self.assertEqual(instance._read_tracking_numbers(), [])
            self.assertTrue(tracking_file.exists())
            data = json.loads(tracking_file.read_text(encoding="utf-8"))
            self.assertEqual(data, {"updated": None, "shipments": {}})

    def test_unwritable_tracking_file_does_not_crash(self):
        with tempfile.TemporaryDirectory() as directory:
            blocker = Path(directory) / "blocker"
            blocker.write_text("x", encoding="utf-8")
            instance = self.make_coordinator([], blocker / "tracking.json")
            self.assertEqual(instance._read_tracking_numbers(), [])


class PollingIntervalTests(unittest.TestCase):
    def setUp(self):
        self.instance = object.__new__(coordinator.HermesTrackingDataUpdateCoordinator)
        self.now = datetime(2026, 12, 22, 13, 30, tzinfo=timezone.utc)

    def shipment(self, status="out_for_delivery", with_window=True):
        shipment = {"status": {"statusCode": status}}
        if with_window:
            shipment["estimatedDeliveryTimeFrame"] = {
                "estimatedFrom": "2026-12-22T13:00:00+00:00",
                "estimatedThrough": "2026-12-22T14:00:00+00:00",
            }
        return shipment

    def test_active_window_uses_ten_minutes(self):
        interval = self.instance._polling_interval(
            {"123": self.shipment()}, self.now
        )
        self.assertEqual(interval, timedelta(minutes=10))

    def test_out_for_delivery_without_window_uses_30_minutes(self):
        interval = self.instance._polling_interval(
            {"123": self.shipment(with_window=False)}, self.now
        )
        self.assertEqual(interval, timedelta(minutes=30))

    def test_normal_polling_uses_60_minutes(self):
        interval = self.instance._polling_interval(
            {"123": self.shipment(status="in_transit", with_window=False)},
            self.now,
        )
        self.assertEqual(interval, timedelta(minutes=60))

    def test_delivered_shipment_does_not_trigger_window_polling(self):
        interval = self.instance._polling_interval(
            {"123": self.shipment(status="delivered")}, self.now
        )
        self.assertEqual(interval, timedelta(minutes=60))

    def test_is_in_delivery(self):
        instance = object.__new__(coordinator.HermesTrackingDataUpdateCoordinator)
        instance.data = {
            "123": {"status": {"statusCode": "out_for_delivery"}},
            "456": {"status": {"statusCode": "in_transit"}},
        }
        self.assertTrue(instance.is_in_delivery("123"))
        self.assertFalse(instance.is_in_delivery("456"))
        self.assertFalse(instance.is_in_delivery("999"))


class DeliveryWindowTests(unittest.TestCase):
    def make_sensor(self, shipment):
        instance = types.SimpleNamespace(data={"123": shipment})
        return sensor.HermesDeliveryWindowSensor(instance, "123", "entry-1")

    def test_formats_window_and_exposes_raw_values(self):
        entity = self.make_sensor({
            "estimatedDeliveryTimeFrame": {
                "estimatedFrom": "2026-12-22T13:25:00+00:00",
                "estimatedThrough": "2026-12-22T14:55:00+00:00",
            },
        })
        self.assertEqual(entity.native_value, "22.12.2026, 13:25 - 14:55")
        self.assertEqual(
            entity.extra_state_attributes["estimated_from"],
            "2026-12-22T13:25:00+00:00",
        )
        self.assertEqual(
            entity.extra_state_attributes["estimated_through"],
            "2026-12-22T14:55:00+00:00",
        )

    def test_single_start_is_supported(self):
        entity = self.make_sensor({
            "estimatedDeliveryTimeFrame": {
                "estimatedFrom": "2026-12-22T16:30:00+00:00",
            },
        })
        self.assertEqual(entity.native_value, "22.12.2026, 16:30")
        self.assertIsNone(entity.extra_state_attributes["estimated_through"])

    def test_missing_window_is_unknown(self):
        entity = self.make_sensor({})
        self.assertIsNone(entity.native_value)
        self.assertEqual(entity.extra_state_attributes, {})

    def test_delivered_window_shows_delivered(self):
        entity = self.make_sensor({"status": {"statusCode": "delivered"}})
        self.assertEqual(entity.native_value, "Zugestellt")


class StatusSensorTests(unittest.TestCase):
    def make_entity(self, shipment):
        instance = types.SimpleNamespace(data={"123": shipment})
        return sensor.HermesStatusSensor(instance, "123", "entry-1")

    def test_status_text_and_attributes(self):
        entity = self.make_entity({
            "status": {
                "statusCode": "in_transit",
                "parcelStatus": "SORTED",
                "description": "Die Sendung wurde bearbeitet",
                "timestamp": "2026-12-22T06:00:00+00:00",
            },
            "events": [{
                "timestamp": "2026-12-22T06:00:00+00:00",
                "statusCode": "in_transit",
                "parcelStatus": "SORTED",
                "description": "Die Sendung wurde bearbeitet",
            }],
            "serviceUrl": "https://www.myhermes.de/...#123",
        })
        self.assertEqual(entity.native_value, "Die Sendung wurde bearbeitet")
        attrs = entity.extra_state_attributes
        self.assertEqual(attrs["status_code"], "in_transit")
        self.assertEqual(attrs["parcel_status"], "SORTED")
        self.assertEqual(len(attrs["events"]), 1)
        self.assertEqual(attrs["events"][0]["parcel_status"], "SORTED")

    def test_delivered_shows_zugestellt(self):
        entity = self.make_entity({
            "status": {"statusCode": "delivered", "description": "Zugestellt"}
        })
        self.assertEqual(entity.native_value, "Zugestellt")

    def test_missing_status_is_unbekannt(self):
        entity = self.make_entity({})
        self.assertEqual(entity.native_value, "unbekannt")


class LastEventSensorTests(unittest.TestCase):
    def test_last_event(self):
        instance = types.SimpleNamespace(data={"123": {
            "events": [{
                "timestamp": "2026-12-22T08:15:00+00:00",
                "statusCode": "out_for_delivery",
                "parcelStatus": "DELIVERY_TOUR_STARTED",
                "description": "Im Zustellfahrzeug",
            }],
        }})
        entity = sensor.HermesLastEventSensor(instance, "123", "entry-1")
        self.assertEqual(entity.native_value, "2026-12-22T08:15:00+00:00")
        self.assertEqual(
            entity.extra_state_attributes["description"], "Im Zustellfahrzeug"
        )

    def test_no_events(self):
        instance = types.SimpleNamespace(data={"123": {"events": []}})
        entity = sensor.HermesLastEventSensor(instance, "123", "entry-1")
        self.assertIsNone(entity.native_value)
        self.assertEqual(entity.extra_state_attributes, {})


class PartySensorTests(unittest.TestCase):
    def test_shipment_sensors_include_parties_only_with_names(self):
        instance = types.SimpleNamespace(data={"123": {
            "details": {
                "sender": {"name": "Beispiel Shop GmbH", "source": "hermes api"},
            },
        }})
        entities = sensor._shipment_sensors(instance, "123", "entry-1")
        ids = {entity.unique_id for entity in entities}
        self.assertEqual(ids, {
            "entry-1_123_status",
            "entry-1_123_last_event",
            "entry-1_123_delivery_window",
            "entry-1_123_sender",
        })

    def test_party_sensor_strips_asterisks(self):
        instance = types.SimpleNamespace(data={"123": {
            "details": {
                "sender": {"name": "**Beispiel Shop GmbH**", "source": "imap mailwatch"},
            },
        }})
        entity = sensor.HermesSenderSensor(instance, "123", "entry-1")
        self.assertEqual(entity.native_value, "Beispiel Shop GmbH")
        self.assertEqual(
            entity.extra_state_attributes, {"source": "imap mailwatch"}
        )


class EntityUniqueIdTests(unittest.TestCase):
    def make_coordinator(self):
        return types.SimpleNamespace(data={
            "123": {"status": {"description": "Ok"}, "events": []},
        })

    def test_unique_ids_are_scoped_per_entry(self):
        instance = self.make_coordinator()
        entities = [
            sensor.HermesStatusSensor(instance, "123", "entry-1"),
            sensor.HermesLastEventSensor(instance, "123", "entry-1"),
            sensor.HermesDeliveryWindowSensor(instance, "123", "entry-1"),
            binary_sensor.HermesLiveTrackingSensor(instance, "123", "entry-1"),
            button.HermesDeleteButton(instance, "123", "entry-1"),
        ]
        self.assertEqual(
            [entity.unique_id for entity in entities],
            [
                "entry-1_123_status",
                "entry-1_123_last_event",
                "entry-1_123_delivery_window",
                "entry-1_123_live",
                "entry-1_123_delete",
            ],
        )

    def test_same_number_in_other_entry_does_not_collide(self):
        instance = self.make_coordinator()
        first = sensor.HermesStatusSensor(instance, "123", "entry-1")
        second = sensor.HermesStatusSensor(instance, "123", "entry-2")
        self.assertNotEqual(first.unique_id, second.unique_id)
        self.assertNotEqual(
            first.device_info["identifiers"], second.device_info["identifiers"]
        )


class BinarySensorTests(unittest.TestCase):
    def test_live_tracking_sensor(self):
        instance = object.__new__(coordinator.HermesTrackingDataUpdateCoordinator)
        instance.data = {
            "123": {"status": {"statusCode": "out_for_delivery", "parcelStatus": "DELIVERY_TOUR_STARTED"}},
        }
        entity = binary_sensor.HermesLiveTrackingSensor(instance, "123", "entry-1")
        self.assertTrue(entity.is_on)
        self.assertEqual(
            entity.extra_state_attributes["parcel_status"], "DELIVERY_TOUR_STARTED"
        )

    def test_api_poll_status_idle_and_success(self):
        entry = types.SimpleNamespace(entry_id="entry-id", title="Hermes Tracking")
        idle = types.SimpleNamespace(api_poll_idle=True, last_api_poll_success=None)
        entity = binary_sensor.HermesApiPollStatusSensor(idle, entry)
        self.assertIsNone(entity.is_on)
        self.assertEqual(entity.icon, "mdi:sleep")
        self.assertEqual(entity.extra_state_attributes, {"status": "idle"})

        ok = types.SimpleNamespace(api_poll_idle=False, last_api_poll_success=True)
        entity = binary_sensor.HermesApiPollStatusSensor(ok, entry)
        self.assertTrue(entity.is_on)
        self.assertEqual(entity.icon, "mdi:check-circle")
        self.assertEqual(entity.extra_state_attributes, {"status": "success"})


class ButtonTests(unittest.IsolatedAsyncioTestCase):
    async def test_mail_poll_button_calls_manual_poll(self):
        instance = types.SimpleNamespace(async_manual_poll=AsyncMock())
        entry = types.SimpleNamespace(
            entry_id="entry-id", title="Hermes Tracking (user@host)"
        )
        entity = button.HermesMailPollButton(instance, entry)
        await entity.async_press()
        instance.async_manual_poll.assert_awaited_once_with()
        self.assertEqual(entity.unique_id, "entry-id_mail_poll")
        self.assertEqual(
            entity.device_info["name"], "Hermes Tracking (user@host)"
        )

    async def test_delete_button_calls_delete_parcel(self):
        instance = types.SimpleNamespace(data={}, async_delete_parcel=AsyncMock())
        entity = button.HermesDeleteButton(instance, "123", "entry-1")
        await entity.async_press()
        instance.async_delete_parcel.assert_awaited_once_with("123")

    async def test_button_setup_works_with_empty_shipments(self):
        instance = types.SimpleNamespace(
            imap_configured=True,
            data={},
            async_add_listener=lambda listener: lambda: None,
        )
        entry = types.SimpleNamespace(
            entry_id="entry-id", title="Hermes Tracking", async_on_unload=Mock()
        )
        hass = types.SimpleNamespace(data={const.DOMAIN: {"entry-id": instance}})
        add_entities = Mock()
        await button.async_setup_entry(hass, entry, add_entities)
        entities = add_entities.call_args.args[0]
        self.assertEqual(len(entities), 1)
        self.assertIsInstance(entities[0], button.HermesMailPollButton)


class SwitchTests(unittest.IsolatedAsyncioTestCase):
    async def test_switch_toggles_automatic_mail_scan(self):
        instance = types.SimpleNamespace(
            mail_scan_enabled=True,
            async_set_mail_scan_enabled=AsyncMock(),
        )
        entry = types.SimpleNamespace(entry_id="entry-id", title="Hermes Tracking")
        entity = switch_platform.HermesMailScanSwitch(instance, entry)

        self.assertEqual(entity.unique_id, "entry-id_mail_scan_enabled")
        self.assertEqual(entity.name, "Hermes Automatischer Mailabruf")
        self.assertTrue(entity.is_on)
        self.assertEqual(entity.icon, "mdi:email-sync")

        await entity.async_turn_off()
        instance.async_set_mail_scan_enabled.assert_awaited_with(False)
        instance.mail_scan_enabled = False
        self.assertEqual(entity.icon, "mdi:email-off")

        await entity.async_turn_on()
        instance.async_set_mail_scan_enabled.assert_awaited_with(True)

    async def test_switch_is_only_created_with_imap(self):
        for imap_configured, expected in ((False, 0), (True, 1)):
            instance = types.SimpleNamespace(imap_configured=imap_configured)
            entry = types.SimpleNamespace(entry_id="entry-id", title="Hermes Tracking")
            hass = types.SimpleNamespace(
                data={const.DOMAIN: {"entry-id": instance}}
            )
            added = []
            await switch_platform.async_setup_entry(hass, entry, added.extend)
            self.assertEqual(len(added), expected)


class EntityHelperTests(unittest.TestCase):
    def test_new_shipments_add_entities_only_once(self):
        listeners = []

        def add_listener(listener):
            listeners.append(listener)
            return lambda: None

        instance = types.SimpleNamespace(data={"123": {}}, async_add_listener=add_listener)
        entry = types.SimpleNamespace(async_on_unload=Mock())
        added = []
        entity_helpers.track_shipment_entities(
            instance,
            entry,
            added.extend,
            lambda coordinator, number: [f"{number}-status", f"{number}-event"],
        )
        self.assertEqual(added, ["123-status", "123-event"])
        instance.data = {"123": {}, "456": {}}
        listeners[0]()
        self.assertEqual(added, ["123-status", "123-event", "456-status", "456-event"])
        listeners[0]()
        self.assertEqual(len(added), 4)

    def test_explicitly_deleted_shipment_can_be_added_again(self):
        listeners = []

        def add_listener(listener):
            listeners.append(listener)
            return lambda: None

        instance = types.SimpleNamespace(
            data={"123": {}},
            deleted_numbers=set(),
            async_add_listener=add_listener,
        )
        entry = types.SimpleNamespace(async_on_unload=Mock())
        added = []
        entity_helpers.track_shipment_entities(
            instance,
            entry,
            added.extend,
            lambda coordinator, number: [f"{number}-status"],
        )
        instance.data = {}
        instance.deleted_numbers.add("123")
        listeners[0]()
        instance.data = {"123": {}}
        instance.deleted_numbers.clear()
        listeners[0]()

        self.assertEqual(added, ["123-status", "123-status"])


class SetupTests(unittest.IsolatedAsyncioTestCase):
    def test_rate_limiter_is_shared_globally(self):
        hass = types.SimpleNamespace(data={})
        first = setup._get_rate_limiter(hass)
        second = setup._get_rate_limiter(hass)
        self.assertIs(first, second)
        self.assertIs(hass.data[const.API_RATE_LIMITER_KEY], first)

    async def test_setup_maps_imap_config_and_registers_timer(self):
        created = []

        class FakeCoordinator:
            def __init__(self, hass, api, tracking_file, **kwargs):
                self.kwargs = kwargs
                self.data = {}
                self.scan_calls = 0
                self.imap_configured = kwargs["imap_cfg"] is not None
                self.mail_scan_interval = timedelta(minutes=kwargs["mail_scan_interval"])
                created.append(self)

            async def async_scan_mailbox(self):
                self.scan_calls += 1
                return 0

            async def async_config_entry_first_refresh(self):
                self.data = {}

            async def async_scheduled_mail_poll(self):
                pass

        entry = types.SimpleNamespace(
            entry_id="entry-id",
            async_on_unload=Mock(),
            data={
                const.CONF_TRACKING_FILE: "/config/tracking.json",
                const.CONF_TRACKING_NUMBERS: ["123"],
                const.CONF_ALLOWED_SENDERS: "@myhermes.de",
                const.CONF_IMAP_HOST: "imap.example.org",
                const.CONF_IMAP_PORT: 993,
                const.CONF_IMAP_USER: "user",
                const.CONF_IMAP_PASS: "password",
                const.CONF_IMAP_MAILBOX: "INBOX",
                const.CONF_MAIL_SCAN_INTERVAL: 5,
            },
        )
        hass = types.SimpleNamespace(
            data={},
            config_entries=types.SimpleNamespace(async_forward_entry_setups=AsyncMock()),
        )
        unsubscribe = Mock()
        with patch.object(setup, "HermesTrackingDataUpdateCoordinator", FakeCoordinator), patch.object(
            setup, "HermesTrackingApi", return_value=object()
        ), patch.object(setup, "async_get_clientsession", return_value=object()), patch.object(
            setup, "async_track_time_interval", return_value=unsubscribe
        ) as track:
            result = await setup.async_setup_entry(hass, entry)

        self.assertTrue(result)
        instance = created[0]
        self.assertEqual(instance.scan_calls, 1)
        self.assertIs(instance.kwargs["entry"], entry)
        self.assertTrue(instance.kwargs["mail_scan_enabled"])
        self.assertEqual(instance.kwargs["mail_scan_interval"], 5)
        self.assertEqual(instance.kwargs["imap_cfg"], {
            "IMAP_HOST": "imap.example.org",
            "IMAP_PORT": 993,
            "MAIL_USER": "user",
            "MAIL_PASS": "password",
            "MAILBOX": "INBOX",
        })
        self.assertEqual(track.call_args.args[0], hass)
        self.assertEqual(track.call_args.args[2], timedelta(minutes=5))
        entry.async_on_unload.assert_called_once_with(unsubscribe)

    def test_config_flow_version_matches(self):
        self.assertEqual(config_flow.HermesTrackingConfigFlow.VERSION, 1)


class TranslationTests(unittest.TestCase):
    def test_no_api_key_and_required_fields_present(self):
        for filename in ("strings.json", "translations/de.json", "translations/en.json"):
            with self.subTest(filename=filename):
                data = json.loads((ROOT / filename).read_text(encoding="utf-8"))
                steps = (
                    data["config"]["step"]["user"],
                    data["options"]["step"]["init"],
                )
                for step in steps:
                    self.assertNotIn("api_key", step["data"])
                    self.assertIn(const.CONF_TRACKING_FILE, step["data"])
                    self.assertIn(const.CONF_TRACKING_NUMBERS, step["data"])
                    self.assertIn(const.CONF_ALLOWED_SENDERS, step["data"])
                    self.assertIn(const.CONF_IMAP_HOST, step["data"])
                self.assertIn("imap_incomplete", data["config"]["error"])
                self.assertIn("invalid_mail_scan_interval", data["config"]["error"])


if __name__ == "__main__":
    unittest.main()
