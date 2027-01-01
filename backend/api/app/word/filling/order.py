"""Says what the second run is to write."""

import pydantic

from app.word.fields import date_styles
from app.word.places import places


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
    for_pdf: bool = False
    # Show the upload as it is, and write no answers.
    as_uploaded: bool = False


# The gallery's order. It holds no answers, so none can reach a preview.
AS_UPLOADED = Order(
    values={}, kinds={}, dates=[], for_pdf=True, as_uploaded=True
)
