"""Words what people are told about fields."""

from collections.abc import Collection

from app import api_models
from app.word import places

_QUOTE_LENGTH = 60
_NOTICES = {
    api_models.NoticeCode.MALFORMED_MARKER: (
        "Text that looks like a field was left as it is: {0}. Write it as "
        "{{{{name}}}} within one line, with a name of up to 100 characters."
    ),
    api_models.NoticeCode.UNSUPPORTED_CONTROL: (
        "A control that cannot be filled was left out: {0}. Use a text, date, "
        "dropdown, combo box or checkbox control instead."
    ),
    api_models.NoticeCode.MARKER_IN_EQUATION: (
        "A name inside an equation was left as it is: {0}. Equations can't "
        "be filled. In Word, type it outside the equation, then upload the "
        "document again."
    ),
    api_models.NoticeCode.LOCKED_CONTENT: (
        "Locked content was left as it is: {0}. To fill it, unlock it in Word "
        "and upload the document again."
    ),
}


def _quote(text: str) -> str:
    text = " ".join(text.split())
    if not text:
        return "an item with no name"
    if len(text) > _QUOTE_LENGTH:
        text = f"{text[: _QUOTE_LENGTH - 1]}\u2026"
    return f"\u201c{text}\u201d"


def notice(skipped: places.Skipped) -> api_models.Notice:
    """Says what was left out and what to do about it.

    Returns:
        The published notice.
    """
    return api_models.Notice(
        code=skipped.code,
        message=_NOTICES[skipped.code].format(_quote(skipped.text)),
    )


def differing_checkboxes(label: str) -> api_models.Notice:
    """Says that boxes with one name are not ticked alike.

    Returns:
        The published notice.
    """
    return api_models.Notice(
        code=api_models.NoticeCode.DIFFERING_CHECKBOXES,
        message=(
            f"Boxes named {_quote(label)} are not all ticked alike, so they "
            "start unticked. Your answer applies to all of them. To start them "
            "ticked, tick every one in Word and upload the document again."
        ),
    )


def conflict(label: str) -> str:
    """Says that places with one name cannot take the same value.

    Returns:
        The message.
    """
    return (
        f"The name {_quote(label)} is used for different kinds of field or "
        "different lists. In Word, select one field, choose Developer, then "
        "Properties, and change both its Title and Tag. (No Developer tab? In "
        "Word's options, tick it under Customize Ribbon.) Then upload the "
        "document again."
    )


_LEFT_OUT = {
    api_models.NoticeCode.LOCKED_CONTENT: "locked content",
    api_models.NoticeCode.UNSUPPORTED_CONTROL: "controls that cannot be filled",
    api_models.NoticeCode.MALFORMED_MARKER: "badly formed {{name}} text",
    api_models.NoticeCode.MARKER_IN_EQUATION: "names inside equations",
}


def no_fields(codes: Collection[api_models.NoticeCode]) -> str:
    """Says that there is nothing to fill, and what was left out.

    Returns:
        The message.
    """
    message = (
        "No fields to fill were found. In Word, type {{name}} where a value "
        "goes, or insert a content control, then upload the document again."
    )
    left_out = [text for code, text in _LEFT_OUT.items() if code in codes]
    if left_out:
        listed = ", ".join(left_out)
        message += f" These were left out: {listed}."
    return message
