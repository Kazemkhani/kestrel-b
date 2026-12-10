"""Where a parcel can start and end, and how heavy it may be.

Seller towns are the four Al Dhafra towns the brief names. Buyer cities are
the UAE cities a festival visitor is likely to drive home to. The Arabic
names are drafts for a native speaker to check.
"""

from __future__ import annotations

from dataclasses import dataclass

# key -> (English name sent to the carrier, Arabic name shown on screen)
SELLER_TOWNS: dict[str, tuple[str, str]] = {
    "liwa": ("Liwa", "ليوا"),
    "mezairaa": ("Mezaira'a", "مزيرعة"),
    "madinat-zayed": ("Madinat Zayed", "مدينة زايد"),
    "ghayathi": ("Ghayathi", "غياثي"),
}

BUYER_CITIES: dict[str, tuple[str, str]] = {
    "abu-dhabi": ("Abu Dhabi", "أبوظبي"),
    "al-ain": ("Al Ain", "العين"),
    "dubai": ("Dubai", "دبي"),
    "sharjah": ("Sharjah", "الشارقة"),
    "ajman": ("Ajman", "عجمان"),
    "umm-al-quwain": ("Umm Al Quwain", "أم القيوين"),
    "ras-al-khaimah": ("Ras Al Khaimah", "رأس الخيمة"),
    "fujairah": ("Fujairah", "الفجيرة"),
    "ruwais": ("Ruwais", "الرويس"),
}

MIN_KG = 1.0
MAX_KG = 5.0
COUNTRY = "AE"


class BadInput(ValueError):
    """A town, city or weight the form does not offer."""


@dataclass(frozen=True)
class Parcel:
    """One domestic UAE parcel: seller town to buyer city, weight in kilograms."""

    town: str
    city: str
    kg: float

    @property
    def town_name(self) -> str:
        return SELLER_TOWNS[self.town][0]

    @property
    def city_name(self) -> str:
        return BUYER_CITIES[self.city][0]


def parse(town: str | None, city: str | None, kg: str | float | None) -> Parcel:
    """Check the three form values and return a Parcel, or raise BadInput."""
    if town not in SELLER_TOWNS:
        raise BadInput("Choose one of the four seller towns.")
    if city not in BUYER_CITIES:
        raise BadInput("Choose a buyer city from the list.")
    try:
        weight = float(kg)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        raise BadInput("Weight must be a number from 1 to 5 kg.") from None
    if not MIN_KG <= weight <= MAX_KG:
        raise BadInput("Weight must be from 1 to 5 kg.")
    return Parcel(town=town, city=city, kg=round(weight, 1))
