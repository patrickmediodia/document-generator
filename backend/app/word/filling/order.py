"""Says what the second run is to write, checked and counted by the app."""

import datetime

import pydantic

from app.word import answers
from app.word import date_styles
from app.word import dates
from app.word import results


class WrittenDate(date_styles.DateStyle):
    """The text of one field's date in one style."""

    text: str


class Order(pydantic.BaseModel, extra="forbid"):
    """What the second run fills the places with."""

    # By field ID. A date is written as YYYY-MM-DD, or empty.
    values: dict[str, str | bool]
    dates: list[WrittenDate]


def _written(use: date_styles.DateUse, value: answers.Value) -> WrittenDate:
    text = ""
    if isinstance(value, datetime.date):
        text = dates.write(value, use.picture, use.language)
    return WrittenDate(
        field=use.field,
        picture=use.picture,
        language=use.language,
        text=text,
    )


def _sent(value: answers.Value) -> str | bool:
    if value is None:
        return ""
    if isinstance(value, datetime.date):
        return value.isoformat()
    return value


def make(scan: results.Accepted, sent: dict[str, str | bool]) -> Order:
    """Checks the answers and writes the dates.

    Args:
        scan: What the first run found.
        sent: The answers, by field ID.

    Returns:
        What the second run is to write.

    Raises:
        errors.RefusedError: An answer does not suit its field, or the answers
            would add too much.
    """
    values = answers.read(scan.fields, sent)
    written = [_written(use, values.get(use.field)) for use in scan.dates]
    added = sum(
        answers.cost(value) * scan.places.get(key, 0)
        for key, value in values.items()
        if isinstance(value, str)
    )
    added += sum(
        answers.cost(date.text) * use.places
        for date, use in zip(written, scan.dates, strict=True)
    )
    answers.require_room(added)
    return Order(
        values={key: _sent(value) for key, value in values.items()},
        dates=written,
    )
