"""Where a parcel can start and end, and how heavy it may be.

Seller towns are the four Al Dhafra towns the brief names. Buyer cities are
the UAE cities a festival visitor is likely to drive home to, and the main
cities of the five neighbouring Gulf countries (Saudi Arabia, Oman, Qatar,
Bahrain, Kuwait). The Arabic names are drafts for a native speaker to check.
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
    "riyadh": ("Riyadh", "الرياض"),
    "jeddah": ("Jeddah", "جدة"),
    "dammam": ("Dammam", "الدمام"),
    "muscat": ("Muscat", "مسقط"),
    "sohar": ("Sohar", "صحار"),
    "buraimi": ("Al Buraimi", "البريمي"),
    "doha": ("Doha", "الدوحة"),
    "manama": ("Manama", "المنامة"),
    "kuwait-city": ("Kuwait City", "مدينة الكويت"),
}

# ISO country code -> (English, Arabic), in the order the form lists them. The UAE first.
COUNTRIES: dict[str, tuple[str, str]] = {
    "AE": ("United Arab Emirates", "الإمارات"),
    "SA": ("Saudi Arabia", "السعودية"),
    "OM": ("Oman", "عُمان"),
    "QA": ("Qatar", "قطر"),
    "BH": ("Bahrain", "البحرين"),
    "KW": ("Kuwait", "الكويت"),
}

CITY_COUNTRY: dict[str, str] = {
    **{key: "AE" for key in ("abu-dhabi", "al-ain", "dubai", "sharjah", "ajman", "umm-al-quwain", "ras-al-khaimah", "fujairah", "ruwais")},
    **{key: "SA" for key in ("riyadh", "jeddah", "dammam")},
    **{key: "OM" for key in ("muscat", "sohar", "buraimi")},
    "doha": "QA",
    "manama": "BH",
    "kuwait-city": "KW",
}

MIN_KG = 1.0
MAX_KG = 5.0
COUNTRY = "AE"  # every parcel starts in the UAE
# Customs value stated for a parcel leaving the UAE (FedEx and Aramex ask for one). An assumption the page states.
CUSTOMS_VALUE_AED = 100
CONTENTS = "Dates and date products"


class BadInput(ValueError):
    """A town, city or weight the form does not offer. `field` is town, city or kg."""

    def __init__(self, field: str, message: str):
        super().__init__(message)
        self.field = field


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

    @property
    def country(self) -> str:
        """The destination's ISO code; the origin is always the UAE."""
        return CITY_COUNTRY[self.city]

    @property
    def international(self) -> bool:
        return self.country != COUNTRY


def parse(town: str | None, city: str | None, kg: str | float | None) -> Parcel:
    """Check the three form values and return a Parcel, or raise BadInput."""
    if town not in SELLER_TOWNS:
        raise BadInput("town", "Choose one of the four seller towns.")
    if city not in BUYER_CITIES:
        raise BadInput("city", "Choose a destination from the list.")
    try:
        weight = float(kg)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        raise BadInput("kg", "Weight must be a number from 1 to 5 kg.") from None
    if not MIN_KG <= weight <= MAX_KG:
        raise BadInput("kg", "Weight must be from 1 to 5 kg.")
    return Parcel(town=town, city=city, kg=round(weight, 1))
