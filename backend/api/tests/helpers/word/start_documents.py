"""Builds controls that hold a value, and reads how their fields start."""

from collections.abc import Mapping

import documents

from app.word import check
from app.word import results
from app.word.values import date_starts

SHOWING = "<w:showingPlcHdr/>"


def text(content: str, tag: str = "a", mark: str = "") -> str:
    """Builds a plain text control around runs.

    Returns:
        The control, in a paragraph of its own.
    """
    return _paragraph(
        documents.control(mark + documents.TEXT, content, tag=tag)
    )


def run(value: str) -> str:
    """Builds one run that keeps its spaces.

    Returns:
        The run's XML.
    """
    return f'<w:r><w:t xml:space="preserve">{value}</w:t></w:r>'


def choice(shown: str, element: str = "dropDownList", tag: str = "a") -> str:
    """Builds a list control with the options `Red` and `Green`.

    Returns:
        The control, in a paragraph of its own.
    """
    listed = documents.choices(element, ("Red", "r"), ("Green", "g"))
    return _paragraph(documents.control(listed, run(shown), tag=tag))


def date(
    shown: str,
    stored: str | None,
    picture: str = "d MMMM yyyy",
    language: str = "en-GB",
    tag: str = "a",
) -> str:
    """Builds a date control with a stored date.

    Returns:
        The control, in a paragraph of its own.
    """
    full = "" if stored is None else f' w:fullDate="{stored}T00:00:00Z"'
    kind = (
        f'<w:date{full}><w:dateFormat w:val="{picture}"/>'
        f'<w:lid w:val="{language}"/></w:date>'
    )
    return _paragraph(documents.control(kind, run(shown), tag=tag))


def asking(control: str) -> str:
    """Marks a date control as showing its prompt.

    Returns:
        The control with the mark.
    """
    return control.replace("<w:date", f"{SHOWING}<w:date", 1)


def _paragraph(content: str) -> str:
    return f"<w:p>{content}</w:p>"


def scan(content: bytes) -> results.Accepted:
    """Checks a document and settles its dates, as an upload does.

    Returns:
        What the upload stores.
    """
    found = check.examine(content)
    assert isinstance(found, results.Accepted), found
    return date_starts.settle(found)


def starts(found: results.Accepted) -> Mapping[str, str]:
    """Reads how each field starts, leaving out checkboxes.

    Returns:
        The start of each field, by its ID.
    """
    described = (field.root.model_dump() for field in found.fields)
    return {
        str(field["id"]): str(field["start"])
        for field in described
        if "start" in field
    }


def answers(found: results.Accepted) -> dict[str, str | bool]:
    """Answers every field with what it starts with.

    Returns:
        The answers, by field ID.
    """
    return dict(starts(found))


def notices(found: results.Accepted) -> list[str]:
    """Reads the messages about fields that start empty.

    Returns:
        The messages.
    """
    return [
        notice.message
        for notice in found.notices
        if notice.code == "starts_empty"
    ]
