"""DHL Express, MyDHL API, GET /rates on the test server.

Request and response shape: MyDHL API (DHL Express) version 2, "Retrieve
Rates for a one piece shipment". DHL asks for box sizes, so every request
uses one small box of 30 x 20 x 15 cm; README.md says so. A parcel to a
neighbouring country is goods, so it is marked customs declarable. The
cheapest product with an AED price is kept.
"""

from __future__ import annotations

from typing import Any

import httpx

from shipping.carriers.base import NO_SERVICE, Carrier, as_list, decode, ship_date, to_float, to_int
from shipping.models import Quote
from shipping.places import COUNTRY, Parcel

BOX_CM = (30, 20, 15)


class DHL(Carrier):
    key = "dhl"
    name = "DHL Express"
    host = "express.api.dhl.com"
    url = f"https://{host}/mydhlapi/test/rates"
    env = ("DHL_API_KEY", "DHL_API_SECRET", "DHL_ACCOUNT_NUMBER")

    def params(self, parcel: Parcel, creds: dict[str, str]) -> dict[str, Any]:
        length, width, height = BOX_CM
        return {
            "accountNumber": creds["DHL_ACCOUNT_NUMBER"],
            "originCountryCode": COUNTRY,
            "originCityName": parcel.town_name,
            "destinationCountryCode": parcel.country,
            "destinationCityName": parcel.city_name,
            "weight": parcel.kg,
            "length": length,
            "width": width,
            "height": height,
            "plannedShippingDate": ship_date().isoformat(),
            "isCustomsDeclarable": "true" if parcel.international else "false",
            "unitOfMeasurement": "metric",
        }

    async def ask(self, client: httpx.AsyncClient, parcel: Parcel, creds: dict[str, str]) -> tuple[int, Any]:
        response = await client.get(
            self.url,
            params=self.params(parcel, creds),
            auth=(creds["DHL_API_KEY"], creds["DHL_API_SECRET"]),
            headers={"Accept": "application/json"},
        )
        return decode(response)

    def parse(self, status: int, body: Any, source: str) -> Quote:
        if not isinstance(body, dict):
            return self.unusable(source)
        if status != 200:
            said = f"{body.get('title', '')} {body.get('detail', '')}"
            if status == 404 or NO_SERVICE.search(said):
                return self.none_here(source)
            return self.unusable(source)
        options = []
        for product in as_list(body.get("products")):
            if not isinstance(product, dict):
                continue
            prices = [p for p in as_list(product.get("totalPrice")) if isinstance(p, dict)]
            aed = [to_float(p.get("price")) for p in prices if str(p.get("priceCurrency", "")).upper() == "AED"]
            aed = [p for p in aed if p is not None and p > 0]
            if not aed:
                continue
            days = to_int((product.get("deliveryCapabilities") or {}).get("totalTransitDays"))
            options.append((min(aed), days, product.get("productName")))
        if not options:
            return self.none_here(source) if body.get("products") == [] else self.unusable(source)
        price, days, service = min(options, key=lambda o: o[0])
        return self.ok(source, price, days, days, service)
