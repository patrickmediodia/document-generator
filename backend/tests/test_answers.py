"""Tests which answers the fields of a document accept."""

import datetime

from hypothesis import given
from hypothesis import strategies
import pytest

from app import api_models
from app import errors
from app.word import answers

_EXTRA: dict[str, dict[str, object]] = {
    "text": {},
    "checkbox": {},
    "date": {"date_format": "d MMMM yyyy"},
    "choice": {
        "allows_other": False,
        "options": [{"label": "30 days", "value": "30"}],
    },
}


def _field(
    kind: str, identifier: str = "a", occurrences: int = 1, **changes: object
) -> api_models.TemplateField:
    common: dict[str, object] = {
        "id": identifier,
        "label": f"Field {identifier}",
        "type": kind,
        "occurrences": occurrences,
    }
    return api_models.TemplateField.model_validate(
        common | _EXTRA[kind] | changes
    )


@pytest.mark.parametrize(
    ("kind", "blank"),
    [("text", ""), ("choice", ""), ("date", None), ("checkbox", False)],
)
def test_reads_a_missing_answer_as_blank(kind: str, blank: object) -> None:
    """Checks that every field gets a value."""
    assert answers.read([_field(kind)], {}) == {"a": blank}


@pytest.mark.parametrize("kind", ["text", "choice", "date"])
def test_accepts_an_empty_answer(kind: str) -> None:
    """Checks that blank answers are allowed."""
    assert not answers.read([_field(kind)], {"a": ""})["a"]


@pytest.mark.parametrize(
    ("kind", "answer", "value"),
    [
        ("text", "a\r\nb\x00", "a\nb"),
        ("text", "x" * 10_000, "x" * 10_000),
        ("choice", "30 days", "30 days"),
        ("date", "2028-02-29", datetime.date(2028, 2, 29)),
        ("checkbox", True, True),
        ("checkbox", False, False),
    ],
)
def test_accepts_an_answer_that_suits_its_field(
    kind: str, answer: str | bool, value: object
) -> None:
    """Checks each type of field."""
    assert answers.read([_field(kind)], {"a": answer}) == {"a": value}


def test_accepts_any_text_for_a_list_that_allows_other_values() -> None:
    """Checks a combo box."""
    field = _field("choice", allows_other=True)

    assert answers.read([field], {"a": "Never"}) == {"a": "Never"}


@pytest.mark.parametrize(
    ("kind", "answer"),
    [
        ("text", True),
        ("choice", "secret"),
        ("choice", "30"),
        ("choice", False),
        ("date", "secret"),
        ("date", "2027-02-29"),
        ("date", "20270101"),
        ("date", "2027-W01-1"),
        ("date", "2027-01-01T00:00"),
        ("date", "\u0662\u0660\u0662\u0667-01-01"),
        ("date", True),
        ("checkbox", "secret"),
        ("checkbox", ""),
    ],
)
def test_refuses_a_value_its_field_cannot_take(
    kind: str, answer: str | bool
) -> None:
    """Checks that the message quotes the label and never the value."""
    with pytest.raises(errors.RefusedError) as refusal:
        answers.read([_field(kind)], {"a": answer})

    assert refusal.value.code == api_models.ErrorCode.INVALID_ANSWERS
    assert "\u201cField a\u201d" in refusal.value.message
    assert "secret" not in refusal.value.message
    assert refusal.value.__suppress_context__ or not refusal.value.__context__


def test_refuses_an_unknown_field_without_repeating_its_id() -> None:
    """Checks that the message says to reload the form."""
    with pytest.raises(errors.RefusedError) as refusal:
        answers.read([_field("text")], {"secret": "secret"})

    assert refusal.value.code == api_models.ErrorCode.INVALID_ANSWERS
    assert "secret" not in refusal.value.message
    assert "Reload the form" in refusal.value.message


@pytest.mark.parametrize("kind", ["text", "choice"])
def test_limits_one_answer_to_ten_thousand_characters(kind: str) -> None:
    """Checks that a longer answer is too large, not invalid."""
    field = _field("text") if kind == "text" else _field(kind, allows_other=True)

    with pytest.raises(errors.RefusedError) as refusal:
        answers.read([field], {"a": "secret" + "x" * 9_995})

    assert refusal.value.code == api_models.ErrorCode.ANSWERS_TOO_LARGE
    assert "\u201cField a\u201d" in refusal.value.message
    assert "secret" not in refusal.value.message


@pytest.mark.parametrize(
    ("answer", "occurrences"),
    [("x" * 10_000, 500), ("\n" * 10_000, 25), ("\t" * 10_000, 25)],
    ids=["characters", "line-breaks", "tabs"],
)
def test_limits_the_text_that_answers_add(
    answer: str, occurrences: int
) -> None:
    """Checks five million characters, with 20 for a line break or tab."""
    within = _field("text", occurrences=occurrences)
    over = _field("text", identifier="b", occurrences=1)

    assert answers.read([within], {"a": answer})
    with pytest.raises(errors.RefusedError) as refusal:
        answers.read([within, over], {"a": answer, "b": "y"})

    assert refusal.value.code == api_models.ErrorCode.ANSWERS_TOO_LARGE


@given(strategies.text(strategies.characters()) | strategies.booleans())
def test_refuses_or_gives_text_that_xml_can_hold(answer: str | bool) -> None:
    """Checks that no answer raises anything but a refusal."""
    try:
        value = answers.read([_field("text")], {"a": answer})["a"]
    except errors.RefusedError:
        return

    assert isinstance(value, str)
    value.encode("utf-8")
