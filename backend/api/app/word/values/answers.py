"""Checks answers against the fields that they fill."""

from collections.abc import Mapping, Sequence
import datetime
import re

from app import errors
from app import shared_models
from app.word.values import run_text

MAX_ANSWER_LENGTH = 10_000
MAX_ADDED_CHARACTERS = 5_000_000
# A line break or tab is an element of its own, which costs far more memory.
_ELEMENT_COST = 20
_DATE = re.compile("[0-9]{4}-[0-9]{2}-[0-9]{2}")
# What a field is filled with. None is a blank date.
Value = str | bool | datetime.date | None


def _invalid(label: str, expected: str) -> errors.RefusedError:
    return errors.RefusedError(
        shared_models.ErrorCode.INVALID_ANSWERS,
        f"The answer for \u201c{label}\u201d must be {expected}.",
    )


def _text(label: str, *, answer: str | bool) -> str:
    if not isinstance(answer, str):
        raise _invalid(label, "text")
    text = run_text.clean(answer)
    if len(text) > MAX_ANSWER_LENGTH:
        raise errors.RefusedError(
            shared_models.ErrorCode.ANSWERS_TOO_LARGE,
            f"The answer for \u201c{label}\u201d is over "
            f"{MAX_ANSWER_LENGTH:,} characters. Shorten it, then try again.",
        )
    return text


def _choice(field: shared_models.ChoiceField, *, answer: str | bool) -> str:
    if field.allows_other:
        return _text(field.label, answer=answer)
    if answer != "" and answer not in [item.label for item in field.options]:
        raise _invalid(field.label, "one of the listed options, or empty")
    return run_text.clean(str(answer))


def _date(label: str, *, answer: str | bool) -> datetime.date | None:
    if answer == "":
        return None
    if isinstance(answer, str) and _DATE.fullmatch(answer):
        try:
            return datetime.date.fromisoformat(answer)
        except ValueError:
            # Its message holds the answer, so it goes no further.
            pass
    raise _invalid(label, "a real date written as YYYY-MM-DD, or empty")


def _checked(label: str, *, answer: str | bool) -> bool:
    if not isinstance(answer, bool):
        raise _invalid(label, "true or false")
    return answer


def _value(
    field: shared_models.TemplateField, *, answer: str | bool | None
) -> Value:
    """Reads the answer of one field.

    Args:
        field: The field.
        answer: What was sent for it, or None if nothing was.

    Returns:
        The value to fill the field with.
    """
    match field.root:
        case shared_models.CheckboxField(label=label):
            return _checked(label, answer=False if answer is None else answer)
        case shared_models.DateField(label=label):
            return _date(label, answer="" if answer is None else answer)
        case shared_models.ChoiceField() as choice:
            return _choice(choice, answer="" if answer is None else answer)
        case shared_models.TextField(label=label):
            return _text(label, answer="" if answer is None else answer)


def cost(text: str) -> int:
    """Weighs a text by what writing it once takes.

    Returns:
        Its length, with 20 for a line break or tab.
    """
    elements = text.count("\n") + text.count("\t")
    return len(text) + elements * (_ELEMENT_COST - 1)


def require_room(added: int) -> None:
    """Limits the text that answers add to a document.

    Args:
        added: The cost of every text, once for each place it is written.

    Raises:
        errors.RefusedError: It is too much.
    """
    if added > MAX_ADDED_CHARACTERS:
        raise errors.RefusedError(
            shared_models.ErrorCode.ANSWERS_TOO_LARGE,
            "The answers would add too much text to the document. Shorten "
            "the answers that appear in many places.",
        )


def read(
    fields: Sequence[shared_models.TemplateField],
    answers: Mapping[str, str | bool],
) -> dict[str, Value]:
    """Gives every field the value to fill it with.

    Args:
        fields: The fields of the document.
        answers: What was sent, by field ID.

    Returns:
        A value for each field, by field ID. A missing answer is blank.

    Raises:
        errors.RefusedError: An answer is for no field, does not suit its
            field or is too long.
    """
    if answers.keys() - {field.root.id for field in fields}:
        raise errors.RefusedError(
            shared_models.ErrorCode.INVALID_ANSWERS,
            "An answer is for a field that this template does not have. "
            "Reload the form, then try again. If that does not help and you "
            "still have the template's Word file, delete the template for "
            "good and upload that file again.",
        )
    return {
        field.root.id: _value(field, answer=answers.get(field.root.id))
        for field in fields
    }
