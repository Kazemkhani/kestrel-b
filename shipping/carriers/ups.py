"""UPS Rating API (Shoptimeintransit) on the UPS customer integration environment.

Request and response shape: UPS Developer Kit, OAuth Client Credentials and
Rating API version v2409. One OAuth token is kept until shortly before it
expires. Error code 111210 is UPS's "service unavailable between the
selected locations". RatedShipment comes as one object or a list.
"""

from __future__ import annotations

import uuid
from typing import Any

import httpx

from shipping.carriers.base import NO_SERVICE, Carrier, TokenCache, TokenRefused, as_list, decode, ship_date, to_float, to_int
from shipping.models import Quote
from shipping.places import COUNTRY, Parcel

NO_SERVICE_CODES = {"111210"}


class UPS(Carrier):
    key = "ups"
    name = "UPS"
    host = "wwwcie.ups.com"
    token_url = f"https://{host}/security/v1/oauth/token"
    url = f"https://{host}/api/rating/v2409/Shoptimeintransit"
    env = ("UPS_CLIENT_ID", "UPS_CLIENT_SECRET", "UPS_ACCOUNT_NUMBER")
    tokens = TokenCache()

    def body(self, parcel: Parcel, creds: dict[str, str]) -> dict[str, Any]:
        origin = {"City": parcel.town_name, "CountryCode": COUNTRY}
        return {
            "RateRequest": {
                "Request": {"RequestOption": "Shoptimeintransit"},
                "Shipment": {
                    "Shipper": {"ShipperNumber": creds["UPS_ACCOUNT_NUMBER"], "Address": origin},
                    "ShipFrom": {"Address": origin},
                    "ShipTo": {"Address": {"City": parcel.city_name, "CountryCode": parcel.country}},
                    "Package": {
                        "PackagingType": {"Code": "02"},
                        "PackageWeight": {"UnitOfMeasurement": {"Code": "KGS"}, "Weight": f"{parcel.kg:.1f}"},
                    },
                    "DeliveryTimeInformation": {
                        "PackageBillType": "03",
                        "Pickup": {"Date": ship_date().strftime("%Y%m%d")},
                    },
                },
            }
        }

    async def token(self, client: httpx.AsyncClient, creds: dict[str, str]) -> str:
        client_id, secret = creds["UPS_CLIENT_ID"], creds["UPS_CLIENT_SECRET"]
        cached = self.tokens.get(client_id, secret)
        if cached:
            return cached
        response = await client.post(
            self.token_url,
            data={"grant_type": "client_credentials"},
            auth=(client_id, secret),
            headers={"x-merchant-id": creds["UPS_ACCOUNT_NUMBER"]},
        )
        status, body = decode(response)
        if status != 200 or not isinstance(body, dict) or not body.get("access_token"):
            raise TokenRefused("UPS gave no token")
        self.tokens.put(client_id, secret, body["access_token"], body.get("expires_in"))
        return body["access_token"]

    async def ask(self, client: httpx.AsyncClient, parcel: Parcel, creds: dict[str, str]) -> tuple[int, Any]:
        token = await self.token(client, creds)
        response = await client.post(
            self.url,
            json=self.body(parcel, creds),
            headers={
                "Authorization": f"Bearer {token}",
                "transId": uuid.uuid4().hex,
                "transactionSrc": "silah",
                "Accept": "application/json",
            },
        )
        return decode(response)

    def parse(self, status: int, body: Any, source: str) -> Quote:
        if not isinstance(body, dict):
            return self.unusable(source)
        errors = [e for e in as_list((body.get("response") or {}).get("errors")) if isinstance(e, dict)]
        if errors:
            codes = {str(e.get("code", "")) for e in errors}
            words = " ".join(str(e.get("message", "")) for e in errors)
            if codes & NO_SERVICE_CODES or NO_SERVICE.search(words):
                return self.none_here(source)
            return self.unusable(source)
        if status != 200:
            return self.unusable(source)
        options = []
        for rated in as_list((body.get("RateResponse") or {}).get("RatedShipment")):
            if not isinstance(rated, dict):
                continue
            total = rated.get("TotalCharges") or {}
            price = to_float(total.get("MonetaryValue"))
            if price is None or price <= 0 or str(total.get("CurrencyCode", "")).upper() != "AED":
                continue
            service_summary = (rated.get("TimeInTransit") or {}).get("ServiceSummary") or {}
            arrival = service_summary.get("EstimatedArrival") or {}
            days = to_int(arrival.get("BusinessDaysInTransit")) or to_int(
                (rated.get("GuaranteedDelivery") or {}).get("BusinessDaysInTransit")
            )
            service = (service_summary.get("Service") or {}).get("Description")
            options.append((price, days, service or (rated.get("Service") or {}).get("Description")))
        if not options:
            return self.unusable(source)
        price, days, service = min(options, key=lambda o: o[0])
        return self.ok(source, price, days, days, service)
