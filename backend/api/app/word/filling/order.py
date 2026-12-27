"""Says what the second run is to write."""

import pydantic

from app.word.fields import places
from app.word.values import date_styles


class WrittenDate(date_styles.DateStyle):
    """The text of one field's date in one style."""

    text: str


class Order(pydantic.BaseModel, extra="forbid"):
    """What the second run fills the places with."""

    # By field ID. A date is written as YYYY-MM-DD, or empty.
    values: dict[str, str | bool]
    # The kind of each field, by its ID.
    kinds: dict[str, places.Kind]
    dates: list[WrittenDate]
    # The IDs of the fields whose answer is what they start with.
    kept: set[str] = pydantic.Field(default_factory=set)
    # Whether LibreOffice is to make a PDF of the copy.
    for_pdf: bool = False
