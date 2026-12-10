"""The four carrier adapters, in the order the page shows them."""

from shipping.carriers.aramex import Aramex
from shipping.carriers.base import Carrier, redact_httpx_logs
from shipping.carriers.dhl import DHL
from shipping.carriers.fedex import FedEx
from shipping.carriers.ups import UPS

ALL: tuple[Carrier, ...] = (Aramex(), DHL(), FedEx(), UPS())
BY_KEY: dict[str, Carrier] = {c.key: c for c in ALL}

redact_httpx_logs()

__all__ = ["ALL", "BY_KEY", "Carrier"]
