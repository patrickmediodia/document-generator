"""Tests what each date field starts with."""

import documents
import pytest
import start_documents as built

_DAY = "2026-09-15"
_UNKNOWN = "stored date"
_DIFFERING = "do not all say the same"


def _start(*controls: str) -> tuple[str, list[str]]:
    found = built.scan(documents.docx("".join(controls)))
    return built.starts(found)["name:a"], built.notices(found)


@pytest.mark.parametrize(
    ("shown", "picture", "language"),
    [
        ("15 September 2026", "d MMMM yyyy", "en-GB"),
        ("15 SEPTEMBER 2026", "d MMMM yyyy", "en-GB"),
        ("15\u00a0September  2026", "d MMMM yyyy", "en-GB"),
        ("15 Sep 2026", "d MMM yyyy", "en-GB"),
        ("15 Sep. 2026", "d MMM yyyy", "en-GB"),
        ("15 Sept 2026", "d MMM yyyy", "en-GB"),
        ("15 Sep 2026", "d MMMM yyyy", "en-GB"),
        ("15/09/2026", "dd/MM/yyyy", "en-GB"),
        ("9/15/2026", "M/d/yyyy", "en-US"),
        ("15 września 2026", "d MMMM yyyy", "pl-PL"),
        ("15 wrz 2026", "d MMMM yyyy", "pl-PL"),
        ("tiistai 15. syyskuuta 2026", "dddd d. MMMM yyyy", "fi-FI"),
    ],
)
def test_starts_with_the_stored_date_that_the_text_says(
    shown: str, picture: str, language: str
) -> None:
    """Checks the control's own format and language."""
    body = built.date(shown, _DAY, picture, language)

    assert _start(body) == (_DAY, [])


@pytest.mark.parametrize(
    ("shown", "stored"),
    [
        ("16 September 2026", _DAY),
        ("15 Se 2026", _DAY),
        ("15 October 2026", _DAY),
        ("1 September 52026", _DAY),
        ("15 September 2026", None),
        ("15 September 2026", "2026-13-40"),
        ("next week", _DAY),
        ("x" * 500, _DAY),
    ],
)
def test_text_without_its_stored_date_starts_empty(
    shown: str, stored: str | None
) -> None:
    """Checks a date that the form could show wrongly."""
    start, notices = _start(built.date(shown, stored))

    assert not start
    assert [_UNKNOWN in notice for notice in notices] == [True]


def test_dots_do_not_join_numbers() -> None:
    """Checks that two dates of the same digits stay apart."""
    body = built.date("11.1.2026", "2026-11-01", "d.M.yyyy")

    assert _start(body)[0] == ""


def test_a_prompt_starts_empty_without_a_notice() -> None:
    """Checks a date control that asks for a date."""
    body = built.asking(built.date("Click to enter a date.", None))

    assert _start(body) == ("", [])


def test_places_in_two_formats_agree() -> None:
    """Checks one date written in two ways."""
    short = built.date("15/09/2026", _DAY, "dd/MM/yyyy")

    assert _start(built.date("15 September 2026", _DAY), short) == (_DAY, [])


@pytest.mark.parametrize(
    "other",
    [
        built.date("16/09/2026", "2026-09-16", "dd/MM/yyyy"),
        built.date("16 September 2026", "2026-09-16"),
        built.asking(built.date("Date", None)),
        built.asking(built.date("Date", None, "dd/MM/yyyy")),
    ],
)
def test_places_that_differ_start_empty(other: str) -> None:
    """Checks two places of one style and of two styles."""
    start, notices = _start(built.date("15 September 2026", _DAY), other)

    assert not start
    assert [_DIFFERING in notice for notice in notices] == [True]


def test_places_that_differ_only_in_kinds_of_space_agree() -> None:
    """Checks one date typed with an ordinary and a non-breaking space."""
    plain = built.date("15 September 2026", _DAY)
    unbreaking = built.date("15\u00a0September\u00a02026", _DAY)

    assert _start(plain, unbreaking) == (_DAY, [])
