"""Words what people are told about fields."""

from collections.abc import Collection, Sequence

from app import shared_models
from app.word.fields import left_names
from app.word.fields import starts
from app.word.places import places

_QUOTE_LENGTH = 60
# Notices about what was taken in but may need a change.
TO_CHECK = (
    shared_models.NoticeCode.DIFFERING_CHECKBOXES,
    shared_models.NoticeCode.STARTS_EMPTY,
    shared_models.NoticeCode.DIFFERING_TITLES,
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
    shared_models.NoticeCode.MALFORMED_MARKER: (
        "Text that looks like a field was left as it is: {0}. Write it as "
        "{{{{name}}}} within one line, with a name of up to 100 characters."
    ),
    shared_models.NoticeCode.UNSUPPORTED_CONTROL: (
        "A control that cannot be filled was left out: {0}. Use a text, date, "
        "dropdown, combo box or checkbox control instead."
    ),
    shared_models.NoticeCode.MARKER_IN_EQUATION: (
        "A name inside an equation was left as it is: {0}. Equations can't "
        "be filled. In Word, type it outside the equation, then upload the "
        "document again."
    ),
    shared_models.NoticeCode.LOCKED_CONTENT: (
        "Locked content was left as it is: {0}. To fill it, unlock it in Word "
        "and upload the document again."
    ),
}
_BOX_WITH_WORDS = (
    "A check box that holds more than its symbol was left as it is: {0}. In "
    "Word, move the rest out of the box, then upload the document again."
)


def _quote(text: str) -> str:
    text = " ".join(text.split())
    if not text:
        return "an item with no name"
    if len(text) > _QUOTE_LENGTH:
        text = f"{text[: _QUOTE_LENGTH - 1]}\u2026"
    return f"\u201c{text}\u201d"


def notice(skipped: places.Skipped) -> shared_models.Notice:
    """Says what was left out and what to do about it.

    Returns:
        The published notice.
    """
    message = _BOX_WITH_WORDS if skipped.holds_words else _NOTICES[skipped.code]
    return shared_models.Notice(
        code=skipped.code, message=message.format(_quote(skipped.text))
    )


def differing_checkboxes(label: str) -> shared_models.Notice:
    """Says that boxes with one name are not ticked alike.

    Returns:
        The published notice.
    """
    return shared_models.Notice(
        code=shared_models.NoticeCode.DIFFERING_CHECKBOXES,
        message=(
            f"Boxes named {_quote(label)} are not all ticked alike, so they "
            "start unticked. Your answer applies to all of them. To start them "
            "ticked, tick every one in Word and upload the document again."
        ),
    )


def starts_empty(label: str, problem: starts.Problem) -> shared_models.Notice:
    """Says that a field starts empty although the document holds something.

    Returns:
        The published notice.
    """
    return shared_models.Notice(
        code=shared_models.NoticeCode.STARTS_EMPTY,
        message=f"{_quote(label)} starts empty, because {_WHY_EMPTY[problem]}",
    )


def _listed(quoted: Sequence[str]) -> str:
    before = ", ".join(quoted[:-1])
    return f"{before} and {quoted[-1]}"


def differing_titles(titles: Sequence[str]) -> shared_models.Notice:
    """Says that controls with different titles are one field.

    Args:
        titles: Two titles or more.

    Returns:
        The published notice.
    """
    return shared_models.Notice(
        code=shared_models.NoticeCode.DIFFERING_TITLES,
        message=(
            f"{_listed([_quote(title) for title in titles])} have the same "
            "tag, so they are one field with one answer. To keep them apart, "
            "give each its own tag in Word (Developer, Properties), then "
            "upload the document again."
        ),
    )


_Where = left_names.Where


def _name_left(
    subject: str, advice: str
) -> tuple[shared_models.NoticeCode, str]:
    return (
        shared_models.NoticeCode.NAME_LEFT,
        f"Names in {subject} were left as they are: {{0}}. {advice}",
    )


def _not_filled(
    subject: str, instead: str
) -> tuple[shared_models.NoticeCode, str]:
    return (
        shared_models.NoticeCode.UNSUPPORTED_CONTROL,
        (
            f"{subject} cannot be filled and were left as they are: {{0}}. In "
            f"Word, type {{1}} in their place, or {instead}, then upload the "
            "document again."
        ),
    )


_CHANGE = "Change them in the finished document."
# For each kind of place: its code, its words and what it is called.
_LEFT_PLACES = {
    _Where.LINK: (
        *_name_left(
            "link addresses",
            (
                "The link shows the answer but opens the old address. "
                "Correct the link in the finished document."
            ),
        ),
        "names in link addresses",
    ),
    _Where.KEPT_LINK: (
        shared_models.NoticeCode.NAME_LEFT,
        (
            "Links inside fields have names in their addresses: {0}. If you "
            "leave a field's text unchanged, its link stays, name and all. If "
            "you change the text, the link is removed. To correct a link, "
            "change it in Word, then upload the document again."
        ),
        "names in link addresses",
    ),
    _Where.COMMENT: (
        *_name_left("comments", f"Comments are not filled. {_CHANGE}"),
        "names in comments",
    ),
    _Where.PICTURE: (
        *_name_left(
            "picture descriptions", f"Descriptions are not filled. {_CHANGE}"
        ),
        "names in picture descriptions",
    ),
    _Where.PROPERTY: (
        *_name_left(
            "document properties", f"Properties are not filled. {_CHANGE}"
        ),
        "names in document properties",
    ),
    _Where.INSTRUCTION: (
        *_name_left(
            "Word field instructions",
            (
                "Instructions are not filled. In Word, type the name as "
                "ordinary text instead, then upload the document again."
            ),
        ),
        "names in Word field instructions",
    ),
    _Where.FIELD: (
        *_not_filled(
            "Older form fields and mail merge fields", "use content controls"
        ),
        "older form fields and mail merge fields",
    ),
    _Where.CONTROL: (
        *_not_filled(
            "Controls without settings", "insert new content controls"
        ),
        "controls without settings",
    ),
}


def left(group: left_names.Group) -> shared_models.Notice:
    """Says what stays as it is in one kind of place.

    Returns:
        The published notice.
    """
    code, message, _ = _LEFT_PLACES[group.where]
    quoted = ", ".join(_quote(name) for name in group.names)
    if group.more:
        over = "over " if group.is_over else ""
        quoted += f" and {over}{group.more} more"
    # Only some messages show how to write a name.
    return shared_models.Notice(
        code=code, message=message.format(quoted, "{{name}}")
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
    shared_models.NoticeCode.LOCKED_CONTENT: "locked content",
    shared_models.NoticeCode.UNSUPPORTED_CONTROL: (
        "controls that cannot be filled"
    ),
    shared_models.NoticeCode.MALFORMED_MARKER: "badly formed {{name}} text",
    shared_models.NoticeCode.MARKER_IN_EQUATION: "names inside equations",
}


def no_fields(
    codes: Collection[shared_models.NoticeCode],
    wheres: Sequence[left_names.Where],
) -> str:
    """Says that there is nothing to fill, and what was left out.

    Returns:
        The message.
    """
    message = (
        "No fields to fill were found. In Word, type {{name}} where a value "
        "goes, or insert a content control, then upload the document again."
    )
    left_out = [text for code, text in _LEFT_OUT.items() if code in codes]
    left_out += [_LEFT_PLACES[where][2] for where in wheres]
    if left_out:
        listed = ", ".join(left_out)
        message += f" These were left out: {listed}."
    return message
