"""FedEx Rate API (rate/v1/rates/quotes) on the FedEx sandbox.

Request and response shape: FedEx Developer Portal, OAuth API and Rates and
Transit Times API, version 1. One OAuth token (client credentials) is kept
until shortly before it expires. FedEx writes the UAE dirham as DHS, so a
total in DHS or AED is read as dirhams. A parcel to a neighbouring country
carries one commodity line with the stated customs value. The cheapest
service is kept; transit time comes as words such as ONE_DAY.
"""

from __future__ import annotations

import re
from typing import Any

import httpx

from shipping.carriers.base import NO_SERVICE, Carrier, TokenCache, TokenRefused, as_list, decode, ship_date, to_float
from shipping.models import Quote
from shipping.places import CONTENTS, COUNTRY, CUSTOMS_VALUE_AED, Parcel

DAY_WORDS = {"ONE": 1, "TWO": 2, "THREE": 3, "FOUR": 4, "FIVE": 5, "SIX": 6, "SEVEN": 7, "EIGHT": 8, "NINE": 9, "TEN": 10}
DIRHAM = {"AED", "DHS"}  # FedEx's own code for the UAE dirham is DHS
NO_SERVICE_CODE = re.compile(r"NOSERVICE|NOT\.SERVICED|SERVICE\.NOT\.AVAILABLE|LOCATION\.NOT\.SERVICED", re.I)


def transit_days(word: Any) -> int | None:
    """ONE_DAY -> 1, TWO_DAYS -> 2; anything else -> None."""
    match = re.fullmatch(r"([A-Z]+)_DAYS?", str(word or ""))
    return DAY_WORDS.get(match.group(1)) if match else None


class FedEx(Carrier):
    key = "fedex"
    name = "FedEx"
    host = "apis-sandbox.fedex.com"
    token_url = f"https://{host}/oauth/token"
    url = f"https://{host}/rate/v1/rates/quotes"
    env = ("FEDEX_CLIENT_ID", "FEDEX_CLIENT_SECRET", "FEDEX_ACCOUNT_NUMBER")
    tokens = TokenCache()

    def body(self, parcel: Parcel, creds: dict[str, str]) -> dict[str, Any]:
        shipment: dict[str, Any] = {
            "shipper": {"address": {"city": parcel.town_name, "countryCode": COUNTRY}},
            "recipient": {"address": {"city": parcel.city_name, "countryCode": parcel.country}},
            "shipDateStamp": ship_date().isoformat(),
            "pickupType": "DROPOFF_AT_FEDEX_LOCATION",
            "rateRequestType": ["ACCOUNT", "LIST"],
            "preferredCurrency": "DHS",
            "requestedPackageLineItems": [{"weight": {"units": "KG", "value": parcel.kg}}],
        }
        if parcel.international:
            shipment["customsClearanceDetail"] = {
                "dutiesPayment": {"paymentType": "RECIPIENT"},
                "commodities": [
                    {
                        "description": CONTENTS,
                        "quantity": 1,
                        "quantityUnits": "PCS",
                        "weight": {"units": "KG", "value": parcel.kg},
                        "customsValue": {"amount": CUSTOMS_VALUE_AED, "currency": "DHS"},
                    }
                ],
            }
        return {
            "accountNumber": {"value": creds["FEDEX_ACCOUNT_NUMBER"]},
            "rateRequestControlParameters": {"returnTransitTimes": True},
            "requestedShipment": shipment,
        }

    async def token(self, client: httpx.AsyncClient, creds: dict[str, str]) -> str:
        client_id, secret = creds["FEDEX_CLIENT_ID"], creds["FEDEX_CLIENT_SECRET"]
        cached = self.tokens.get(client_id, secret)
        if cached:
            return cached
        response = await client.post(
            self.token_url,
            data={"grant_type": "client_credentials", "client_id": client_id, "client_secret": secret},
        )
        status, body = decode(response)
        if status != 200 or not isinstance(body, dict) or not body.get("access_token"):
            raise TokenRefused("FedEx gave no token")
        self.tokens.put(client_id, secret, body["access_token"], body.get("expires_in"))
        return body["access_token"]

    async def ask(self, client: httpx.AsyncClient, parcel: Parcel, creds: dict[str, str]) -> tuple[int, Any]:
        token = await self.token(client, creds)
        response = await client.post(
            self.url,
            json=self.body(parcel, creds),
            headers={"Authorization": f"Bearer {token}", "X-locale": "en_US", "Accept": "application/json"},
        )
        return decode(response)

    def parse(self, status: int, body: Any, source: str) -> Quote:
        if not isinstance(body, dict):
            return self.unusable(source)
        errors = [e for e in as_list(body.get("errors")) if isinstance(e, dict)]
        if errors:
            codes = " ".join(str(e.get("code", "")) for e in errors)
            words = " ".join(str(e.get("message", "")) for e in errors)
            if NO_SERVICE_CODE.search(codes) or NO_SERVICE.search(words):
                return self.none_here(source)
            return self.unusable(source)
        if status != 200:
            return self.unusable(source)
        options = []
        replies = as_list((body.get("output") or {}).get("rateReplyDetails"))
        for reply in replies:
            if not isinstance(reply, dict):
                continue
            detail = reply.get("operationalDetail") or {}
            commit = (reply.get("commit") or {}).get("transitDays") or {}
            days_min = transit_days(detail.get("transitTime")) or transit_days(commit.get("minimumTransitTime"))
            days_max = transit_days(detail.get("maximumTransitTime")) or transit_days(commit.get("maximumTransitTime"))
            for rated in as_list(reply.get("ratedShipmentDetails")):
                if not isinstance(rated, dict) or str(rated.get("currency", "")).upper() not in DIRHAM:
                    continue
                price = to_float(rated.get("totalNetCharge"))
                if price is not None and price > 0:
                    options.append((price, days_min, days_max, reply.get("serviceName") or reply.get("serviceType")))
        if not options:
            return self.none_here(source) if replies == [] and "output" in body else self.unusable(source)
        price, days_min, days_max, service = min(options, key=lambda o: o[0])
        return self.ok(source, price, days_min, days_max, service)
