"""Each carrier adapter: reads its example answers, builds a sandbox request, uses only its sandbox host."""

from __future__ import annotations

import asyncio
import base64
import json

import httpx
import pytest
from ship_helpers import FAKE_KEYS, fixture_doc, sandbox_handler

from shipping.cache import QuoteCache
from shipping.carriers import ALL, BY_KEY
from shipping.carriers.fedex import transit_days
from shipping.models import ERROR, FIXTURE, NOT_AVAILABLE, OK, SANDBOX
from shipping.places import Parcel
from shipping.quote import get_quotes

PARCEL = Parcel(town="liwa", city="dubai", kg=2.0)
EXPECTED_OK = {
    # carrier key -> (price in AED, days_min, days_max)
    "aramex": (26.25, None, None),
    "dhl": (48.30, 1, 1),
    "fedex": (41.00, 1, 2),
    "ups": (52.50, 2, 2),
}


def parse_fixture(key: str, name: str, source: str = FIXTURE):
    doc = fixture_doc(key, name)
    return BY_KEY[key].parse(doc["http_status"], doc["body"], source)


def ask_once(key: str, answer: str = "ok"):
    seen: list[httpx.Request] = []
    transport = httpx.MockTransport(sandbox_handler({key: answer}, seen))
    quotes = asyncio.run(get_quotes(PARCEL, environ=FAKE_KEYS, carriers=[BY_KEY[key]], transport=transport, cache=QuoteCache()))
    return quotes[0], seen


# --- every carrier, same checks -------------------------------------------


@pytest.mark.parametrize("key", list(EXPECTED_OK))
def test_ok_example_gives_the_cheapest_aed_price_and_days(key):
    q = parse_fixture(key, "ok")
    price, low, high = EXPECTED_OK[key]
    assert (q.status, q.price_aed, q.days_min, q.days_max) == (OK, price, low, high)
    assert q.source == FIXTURE


@pytest.mark.parametrize("key", list(EXPECTED_OK))
def test_not_available_example_is_read_as_not_available(key):
    assert parse_fixture(key, "not_available").status == NOT_AVAILABLE


@pytest.mark.parametrize("key", list(EXPECTED_OK))
@pytest.mark.parametrize("status,body", [(500, None), (200, None), (200, "text"), (502, {"x": 1}), (200, {})])
def test_an_unusable_answer_is_an_error_not_a_price(key, status, body):
    q = BY_KEY[key].parse(status, body, SANDBOX)
    assert q.status == ERROR and q.price_aed is None


@pytest.mark.parametrize("key", list(EXPECTED_OK))
def test_a_price_in_another_currency_is_never_converted(key):
    raw = json.dumps(fixture_doc(key, "ok")["body"]).replace('"AED"', '"USD"').replace('"DHS"', '"USD"')
    q = BY_KEY[key].parse(200, json.loads(raw), SANDBOX)
    assert q.status == ERROR and q.price_aed is None


@pytest.mark.parametrize("key", list(EXPECTED_OK))
def test_sandbox_call_goes_only_to_the_sandbox_host_and_reads_the_answer(key):
    q, seen = ask_once(key)
    assert q.status == OK and q.source == SANDBOX and q.price_aed == EXPECTED_OK[key][0]
    assert seen and {r.url.host for r in seen} == {BY_KEY[key].host}
    assert all(r.url.scheme == "https" for r in seen)


@pytest.mark.parametrize("key", list(EXPECTED_OK))
def test_sandbox_not_available_answer(key):
    q, _ = ask_once(key, "not_available")
    assert q.status == NOT_AVAILABLE and q.source == SANDBOX


def test_every_adapter_host_is_a_test_system():
    hosts = {c.key: c.host for c in ALL}
    assert hosts == {
        "aramex": "ws.dev.aramex.net",
        "dhl": "express.api.dhl.com",  # path /mydhlapi/test/
        "fedex": "apis-sandbox.fedex.com",
        "ups": "wwwcie.ups.com",
    }
    assert "/mydhlapi/test/" in BY_KEY["dhl"].url


# --- carrier by carrier ---------------------------------------------------


def test_aramex_request_is_a_domestic_uae_parcel_with_the_keys_in_the_body():
    _, seen = ask_once("aramex")
    body = json.loads(seen[0].content)
    assert body["OriginAddress"] == {"City": "Liwa", "CountryCode": "AE"}
    assert body["DestinationAddress"] == {"City": "Dubai", "CountryCode": "AE"}
    assert body["ShipmentDetails"]["ProductGroup"] == "DOM"
    assert body["ShipmentDetails"]["ActualWeight"] == {"Unit": "KG", "Value": 2.0}
    assert body["ClientInfo"]["UserName"] == FAKE_KEYS["ARAMEX_USERNAME"]
    assert body["PreferredCurrencyCode"] == "AED"


def test_aramex_error_that_is_not_about_service_area_is_an_error():
    body = {"HasErrors": True, "Notifications": [{"Code": "ERR00", "Message": "Invalid credentials"}]}
    assert BY_KEY["aramex"].parse(200, body, SANDBOX).status == ERROR


def test_dhl_request_uses_basic_auth_and_city_names():
    _, seen = ask_once("dhl")
    request = seen[0]
    user, _, password = base64.b64decode(request.headers["authorization"].split()[1]).decode().partition(":")
    assert (user, password) == (FAKE_KEYS["DHL_API_KEY"], FAKE_KEYS["DHL_API_SECRET"])
    params = request.url.params
    assert (params["originCityName"], params["destinationCityName"]) == ("Liwa", "Dubai")
    assert params["originCountryCode"] == params["destinationCountryCode"] == "AE"
    assert params["weight"] == "2.0" and params["isCustomsDeclarable"] == "false"


def test_dhl_empty_product_list_means_not_available():
    assert BY_KEY["dhl"].parse(200, {"products": []}, SANDBOX).status == NOT_AVAILABLE


def test_fedex_gets_a_token_once_then_reuses_it():
    seen: list[httpx.Request] = []
    transport = httpx.MockTransport(sandbox_handler({}, seen))
    for kg in (1.0, 2.0):
        asyncio.run(get_quotes(Parcel("liwa", "dubai", kg), environ=FAKE_KEYS, carriers=[BY_KEY["fedex"]], transport=transport, cache=QuoteCache()))
    paths = [r.url.path for r in seen]
    assert paths.count("/oauth/token") == 1 and paths.count("/rate/v1/rates/quotes") == 2
    rate = [r for r in seen if r.url.path.endswith("/quotes")][-1]  # the 2 kg request
    assert rate.headers["authorization"] == "Bearer fake-token"
    body = json.loads(rate.content)
    assert body["requestedShipment"]["shipper"]["address"] == {"city": "Liwa", "countryCode": "AE"}
    assert body["requestedShipment"]["requestedPackageLineItems"] == [{"weight": {"units": "KG", "value": 2.0}}]


def test_fedex_outage_code_is_an_error_not_not_available():
    body = {"errors": [{"code": "SERVICE.UNAVAILABLE.ERROR", "message": "The service is currently unavailable."}]}
    assert BY_KEY["fedex"].parse(503, body, SANDBOX).status == ERROR


def test_fedex_transit_words():
    assert [transit_days(w) for w in ("ONE_DAY", "TWO_DAYS", "SEVEN_DAYS", "UNKNOWN", None)] == [1, 2, 7, None, None]


def test_fedex_refused_token_is_an_error():
    def handle(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"errors": [{"code": "NOT.AUTHORIZED.ERROR"}]})

    q = asyncio.run(get_quotes(PARCEL, environ=FAKE_KEYS, carriers=[BY_KEY["fedex"]], transport=httpx.MockTransport(handle), cache=QuoteCache()))[0]
    assert q.status == ERROR


def test_ups_token_uses_basic_auth_and_rate_request_shape():
    _, seen = ask_once("ups")
    token, rate = seen
    assert token.url.path == "/security/v1/oauth/token"
    user, _, password = base64.b64decode(token.headers["authorization"].split()[1]).decode().partition(":")
    assert (user, password) == (FAKE_KEYS["UPS_CLIENT_ID"], FAKE_KEYS["UPS_CLIENT_SECRET"])
    shipment = json.loads(rate.content)["RateRequest"]["Shipment"]
    assert shipment["ShipTo"]["Address"] == {"City": "Dubai", "CountryCode": "AE"}
    assert shipment["Package"]["PackageWeight"] == {"UnitOfMeasurement": {"Code": "KGS"}, "Weight": "2.0"}


def test_ups_single_rated_shipment_object_is_read():
    body = fixture_doc("ups", "ok")["body"]
    body["RateResponse"]["RatedShipment"] = body["RateResponse"]["RatedShipment"][1]
    q = BY_KEY["ups"].parse(200, body, SANDBOX)
    assert (q.status, q.price_aed, q.days_min) == (OK, 64.0, 1)


def test_recorder_scrubs_keys_and_account_fields():
    from shipping.record import scrub

    body = {
        "ClientInfo": {"UserName": "u", "Password": "p", "AccountNumber": 12345},
        "Shipment": {"Shipper": {"ShipperNumber": "A1B2C3"}},
        "note": f"echo {FAKE_KEYS['DHL_API_KEY']}",
        "TotalAmount": {"CurrencyCode": "AED", "Value": 26.25},
    }
    clean = scrub(body, {FAKE_KEYS["DHL_API_KEY"]})
    assert clean["ClientInfo"] == {"UserName": "REDACTED", "Password": "REDACTED", "AccountNumber": "REDACTED"}
    assert clean["Shipment"]["Shipper"]["ShipperNumber"] == "REDACTED"
    assert FAKE_KEYS["DHL_API_KEY"] not in json.dumps(clean)
    assert clean["TotalAmount"] == {"CurrencyCode": "AED", "Value": 26.25}


# --- a parcel to a neighbouring country --------------------------------

ABROAD = Parcel(town="liwa", city="riyadh", kg=2.0)
EXPECTED_ABROAD = {"aramex": (96.0, None), "dhl": (142.5, 2), "fedex": (128.0, 2), "ups": (151.75, 3)}


def ask_abroad(key: str):
    seen: list[httpx.Request] = []
    transport = httpx.MockTransport(sandbox_handler({key: "ok_abroad"}, seen))
    q = asyncio.run(get_quotes(ABROAD, environ=FAKE_KEYS, carriers=[BY_KEY[key]], transport=transport, cache=QuoteCache()))[0]
    return q, seen[-1]


@pytest.mark.parametrize("key", list(EXPECTED_ABROAD))
def test_abroad_example_gives_a_price_and_days(key):
    q = parse_fixture(key, "ok_abroad")
    assert (q.status, q.price_aed, q.days_min) == (OK, *EXPECTED_ABROAD[key])


def test_aramex_abroad_is_express_with_a_customs_value():
    _, request = ask_abroad("aramex")
    body = json.loads(request.content)
    assert body["DestinationAddress"] == {"City": "Riyadh", "CountryCode": "SA"}
    assert (body["ShipmentDetails"]["ProductGroup"], body["ShipmentDetails"]["ProductType"]) == ("EXP", "PPX")
    assert body["ShipmentDetails"]["CustomsValueAmount"] == {"CurrencyCode": "AED", "Value": 100}


def test_dhl_abroad_is_customs_declarable():
    _, request = ask_abroad("dhl")
    params = request.url.params
    assert (params["destinationCountryCode"], params["destinationCityName"]) == ("SA", "Riyadh")
    assert params["isCustomsDeclarable"] == "true"


def test_fedex_abroad_has_one_commodity_and_dirhams_as_dhs():
    _, request = ask_abroad("fedex")
    shipment = json.loads(request.content)["requestedShipment"]
    assert shipment["recipient"]["address"] == {"city": "Riyadh", "countryCode": "SA"}
    assert shipment["preferredCurrency"] == "DHS"
    (commodity,) = shipment["customsClearanceDetail"]["commodities"]
    assert commodity["customsValue"] == {"amount": 100, "currency": "DHS"}


def test_fedex_at_home_has_no_customs_detail():
    _, seen = ask_once("fedex")
    assert "customsClearanceDetail" not in json.loads(seen[-1].content)["requestedShipment"]


def test_ups_abroad_ships_to_the_other_country():
    _, request = ask_abroad("ups")
    ship_to = json.loads(request.content)["RateRequest"]["Shipment"]["ShipTo"]["Address"]
    assert ship_to == {"City": "Riyadh", "CountryCode": "SA"}


@pytest.mark.parametrize("city,code", [("riyadh", "SA"), ("muscat", "OM"), ("doha", "QA"), ("manama", "BH"), ("kuwait-city", "KW"), ("dubai", "AE")])
def test_every_destination_has_its_country(city, code):
    parcel = Parcel("liwa", city, 1.0)
    assert parcel.country == code and parcel.international == (code != "AE")


def test_recorder_keeps_price_and_date_fields_whose_names_only_contain_pin_or_user():
    from shipping.record import scrub

    body = {"ShippingCharges": "42.00", "shippingDate": "2026-12-14", "opinion": "x", "AccountPin": "1234",
            "client_id": "abc", "UserName": "me", "ShipperNumber": "999", "TotalNetCharge": 30}
    clean = scrub(body, set())
    assert clean["ShippingCharges"] == "42.00" and clean["shippingDate"] == "2026-12-14"
    assert clean["opinion"] == "x" and clean["TotalNetCharge"] == 30
    for name in ("AccountPin", "client_id", "UserName", "ShipperNumber"):
        assert clean[name] == "REDACTED", name
