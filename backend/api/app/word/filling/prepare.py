"""Checks the answers and writes the dates, outside the isolated process."""

import datetime

from app import api_models
from app.word import date_starts
from app.word import results
from app.word.fields import date_styles
from app.word.filling import order
from app.word.places import places
from app.word.values import answers
from app.word.values import dates
from app.word.values import run_text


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


def _kept(
    described: list[api_models.TemplateField],
    values: dict[str, answers.Value],
) -> set[str]:
    """Finds the fields whose answer is what the document already says.

    Returns:
        Their IDs.
    """
    return {
        field.root.id
        for field in described
        if not isinstance(field.root, api_models.CheckboxField)
        and field.root.start
        and _sent(values[field.root.id]) == run_text.clean(field.root.start)
    }


def make(
    scan: results.Accepted,
    sent: dict[str, str | bool],
    *,
    for_pdf: bool = False,
) -> order.Order:
    """Checks the answers and writes the dates.

    Args:
        scan: What the first run found.
        sent: The answers, by field ID.
        for_pdf: Whether LibreOffice is to make a PDF of the copy.

    Returns:
        What the second run is to write.

    Raises:
        errors.RefusedError: An answer does not suit its field, or the answers
            would add too much.
    """
    scan = date_starts.settle(scan)
    values = answers.read(scan.fields, sent)
    kept = _kept(scan.fields, values)
    written = [_written(use, values.get(use.field)) for use in scan.dates]
    added = sum(
        answers.cost(value) * scan.place_counts.get(key, 0)
        for key, value in values.items()
        if isinstance(value, str) and key not in kept
    )
    added += sum(
        answers.cost(date.text) * use.place_count
        for date, use in zip(written, scan.dates, strict=True)
        if use.field not in kept
    )
    answers.require_room(added)
    return order.Order(
        values={key: _sent(value) for key, value in values.items()},
        kinds={
            field.root.id: places.Kind(field.root.type) for field in scan.fields
        },
        dates=written,
        kept=kept,
        for_pdf=for_pdf,
    )


def gallery(scan: results.Accepted) -> order.Order:
    """Returns a blank export order with static gallery controls."""
    written = make(scan, {}, for_pdf=True)
    written.for_gallery = True
    return written
