"""Words what people are told about fields."""

from collections.abc import Collection

from app import api_models
from app.word import places
from app.word import starts

_QUOTE_LENGTH = 60
# Notices about what was taken in but may need a change.
TO_CHECK = (
    api_models.NoticeCode.DIFFERING_CHECKBOXES,
    api_models.NoticeCode.STARTS_EMPTY,
)
_WHY_EMPTY = {
    starts.Problem.DIFFERS: (
        "its places do not all say the same. Your answer goes in all of them."
    ),
    starts.Problem.UNSHOWABLE: (
        "it holds something that the form can't show, such as a symbol, "
        "footnote, equation or {{name}} text. Your answer replaces it."
    ),
    starts.Problem.NOT_AN_OPTION: (
        "the text that it shows is not one of its options."
    ),
    starts.Problem.UNKNOWN_DATE: (
        "its text does not match a stored date. To start with it, choose the "
        "date again in Word and upload the document again."
    ),
    starts.Problem.TOO_LONG: (
        "its text is too long to start with. Your answer replaces it."
    ),
    starts.Problem.TOO_MUCH: (
        "the template holds too much text to start with all of it. Your answer "
        "replaces it."
    ),
}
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


def starts_empty(label: str, problem: starts.Problem) -> api_models.Notice:
    """Says that a field starts empty although the document holds something.

    Returns:
        The published notice.
    """
    return api_models.Notice(
        code=api_models.NoticeCode.STARTS_EMPTY,
        message=f"{_quote(label)} starts empty, because {_WHY_EMPTY[problem]}",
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
