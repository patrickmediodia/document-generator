"""Decides what each date field starts with, from what its places show."""

import datetime
import re

from app import shared_models
from app.word import results
from app.word.fields import date_styles
from app.word.fields import field_list
from app.word.fields import notices
from app.word.fields import starts
from app.word.values import dates

# A number, a word or another sign.
_PIECE = re.compile(r"\d+|[^\W\d_]+|[^\w\s]")
_SHORTEST_MONTH = 3


def _pieces(text: str) -> list[str]:
    """Parts a date's text, leaving out capitals, dots and kinds of space.

    Returns:
        The numbers, words and signs.
    """
    plain = text.replace(".", " ").replace("\u2011", "-")
    return _PIECE.findall(plain.casefold())


def _says(shown: str, day: datetime.date, style: date_styles.DateStyle) -> bool:
    """Checks a shown text against a date, written as its control says.

    A month that the picture names can be shortened.

    Returns:
        True if the text says the date.
    """
    written = _pieces(dates.write(day, style.picture, style.language))
    found = _pieces(shown)
    if len(found) != len(written):
        return False
    months: list[str] = []
    if "MMM" in (style.picture or ""):
        # Some languages write a month on its own unlike one after a day.
        for picture in ("MMMM", "d MMMM"):
            months += _pieces(dates.write(day, picture, style.language))
    return all(
        one == other
        or (
            len(one) >= _SHORTEST_MONTH
            and any(
                month.startswith(one) and month.startswith(other)
                for month in months
            )
        )
        for one, other in zip(found, written, strict=True)
    )


def _day(use: date_styles.DateUse, held: starts.Start) -> starts.Start:
    """Reads the date of the places of one style.

    Returns:
        The stored date as the value, if the text says the same.
    """
    if held.stored is None:
        return held
    if not _says(held.value, held.stored, use):
        return starts.Start(problem=starts.Problem.UNKNOWN_DATE)
    return starts.Start(held.stored.isoformat())


def _decided(uses: list[date_styles.DateUse]) -> dict[str, starts.Start]:
    """Puts together what the styles of each field say.

    Returns:
        The start of each date field, by its ID.
    """
    found: dict[str, starts.Start] = {}
    for use in uses:
        day = _day(use, use.start)
        found[use.field] = starts.merged(found.get(use.field, day), day)
    return found


def settle(scan: results.Accepted) -> results.Accepted:
    """Gives each date field its start, and says which start empty.

    Args:
        scan: What the check of the document found.

    Returns:
        The same with the dates decided.
    """
    decided = _decided(scan.dates)
    described: list[shared_models.TemplateField] = []
    added: list[shared_models.Notice] = []
    for field in scan.fields:
        start = decided.get(field.root.id)
        # A date can also stand in the second form of another kind of field.
        if start is None or not isinstance(field.root, shared_models.DateField):
            described.append(field)
            continue
        # The notice about its titles says enough.
        if start.problem and field.root.id not in scan.differing_titles:
            added.append(notices.starts_empty(field.root.label, start.problem))
        described.append(
            shared_models.TemplateField(
                field.root.model_copy(update={"start": start.value})
            )
        )
    to_check = [n for n in scan.notices if n.code in notices.TO_CHECK]
    left_out = [n for n in scan.notices if n.code not in notices.TO_CHECK]
    return scan.model_copy(
        update={
            "fields": described,
            "notices": field_list.arrange(to_check + added, left_out),
        }
    )
