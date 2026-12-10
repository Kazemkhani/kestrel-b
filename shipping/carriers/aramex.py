"""Aramex Rate Calculator, JSON endpoint on the Aramex development server.

Request and response shape: Aramex Shipping Services API, Rate Calculator
(CalculateRate), version 1.0. A parcel inside the UAE is ProductGroup DOM with
ProductType ONP (overnight parcel); one to a neighbouring country is
ProductGroup EXP with ProductType PPX (priority parcel express) and a stated
customs value. The answer carries a total but no transit days, so days are
shown as "not given".
"""

from __future__ import annotations

from typing import Any

import httpx

from shipping.carriers.base import NO_SERVICE, Carrier, decode, to_float
from shipping.models import Quote
from shipping.places import CONTENTS, COUNTRY, CUSTOMS_VALUE_AED, Parcel


class Aramex(Carrier):
    key = "aramex"
    name = "Aramex"
    host = "ws.dev.aramex.net"
    url = f"https://{host}/ShippingAPI.V2/RateCalculator/Service_1_0.svc/json/CalculateRate"
    env = (
        "ARAMEX_USERNAME",
        "ARAMEX_PASSWORD",
        "ARAMEX_ACCOUNT_NUMBER",
        "ARAMEX_ACCOUNT_PIN",
        "ARAMEX_ACCOUNT_ENTITY",
        "ARAMEX_ACCOUNT_COUNTRY",
    )

    def body(self, parcel: Parcel, creds: dict[str, str]) -> dict[str, Any]:
        weight = {"Unit": "KG", "Value": parcel.kg}
        details = {
            "PaymentType": "P",
            "ProductGroup": "EXP" if parcel.international else "DOM",
            "ProductType": "PPX" if parcel.international else "ONP",
            "ActualWeight": weight,
            "ChargeableWeight": weight,
            "NumberOfPieces": 1,
        }
        if parcel.international:
            details["CustomsValueAmount"] = {"CurrencyCode": "AED", "Value": CUSTOMS_VALUE_AED}
            details["DescriptionOfGoods"] = CONTENTS
        return {
            "ClientInfo": {
                "UserName": creds["ARAMEX_USERNAME"],
                "Password": creds["ARAMEX_PASSWORD"],
                "Version": "v1.0",
                "AccountNumber": creds["ARAMEX_ACCOUNT_NUMBER"],
                "AccountPin": creds["ARAMEX_ACCOUNT_PIN"],
                "AccountEntity": creds["ARAMEX_ACCOUNT_ENTITY"],
                "AccountCountryCode": creds["ARAMEX_ACCOUNT_COUNTRY"],
                "Source": 24,
            },
            "Transaction": {"Reference1": "silah-ship-quote"},
            "OriginAddress": {"City": parcel.town_name, "CountryCode": COUNTRY},
            "DestinationAddress": {"City": parcel.city_name, "CountryCode": parcel.country},
            "ShipmentDetails": details,
            "PreferredCurrencyCode": "AED",
        }

    async def ask(self, client: httpx.AsyncClient, parcel: Parcel, creds: dict[str, str]) -> tuple[int, Any]:
        response = await client.post(self.url, json=self.body(parcel, creds), headers={"Accept": "application/json"})
        return decode(response)

    def parse(self, status: int, body: Any, source: str) -> Quote:
        if status != 200 or not isinstance(body, dict):
            return self.unusable(source)
        if body.get("HasErrors"):
            messages = " ".join(str(n.get("Message", "")) for n in body.get("Notifications") or [] if isinstance(n, dict))
            return self.none_here(source) if NO_SERVICE.search(messages) else self.unusable(source)
        total = body.get("TotalAmount") or {}
        price = to_float(total.get("Value"))
        if price is None or str(total.get("CurrencyCode", "")).upper() != "AED":
            return self.unusable(source)  # never convert a currency ourselves
        return self.ok(source, price, None, None, None)  # the answer names no service
