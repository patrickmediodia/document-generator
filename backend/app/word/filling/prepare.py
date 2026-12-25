"""Checks the answers and writes the dates, outside the isolated process."""

import datetime

from app.word import answers
from app.word import date_styles
from app.word import dates
from app.word import places
from app.word import results
from app.word.filling import order


def _written(
    use: date_styles.DateUse, value: answers.Value
) -> order.WrittenDate:
    text = ""
    if isinstance(value, datetime.date):
        text = dates.write(value, use.picture, use.language)
    return order.WrittenDate(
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


def make(scan: results.Accepted, sent: dict[str, str | bool]) -> order.Order:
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
        answers.cost(value) * scan.place_counts.get(key, 0)
        for key, value in values.items()
        if isinstance(value, str)
    )
    added += sum(
        answers.cost(date.text) * use.place_count
        for date, use in zip(written, scan.dates, strict=True)
    )
    answers.require_room(added)
    return order.Order(
        values={key: _sent(value) for key, value in values.items()},
        kinds={
            field.root.id: places.Kind(field.root.type) for field in scan.fields
        },
        dates=written,
    )
