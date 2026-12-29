from typing import Annotated

from pydantic import AfterValidator, StringConstraints

from app.schemas.common import ApiModel, OutModel

CURRENCIES = (
    "AED", "AUD", "BDT", "BRL", "CAD", "CHF", "CNY", "EUR", "GBP", "IDR", "INR", "JPY", "KES", "LKR",
    "MXN", "MYR", "NGN", "NPR", "NZD", "PHP", "PKR", "SAR", "SEK", "SGD", "THB", "USD", "VND", "ZAR",
)  # fmt: skip


def _known_currency(value: str) -> str:
    if value not in CURRENCIES:
        raise ValueError("Choose a currency from the list")
    return value


Currency = Annotated[str, StringConstraints(to_upper=True), AfterValidator(_known_currency)]


class ProfileIn(ApiModel):
    # Optional: it only appears on reports.
    name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] = ""
    currency: Currency


class ProfileOut(OutModel):
    name: str
    currency: str
