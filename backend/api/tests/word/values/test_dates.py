"""Tests dates written as a Word date picture says."""

import datetime

from hypothesis import given
from hypothesis import strategies
import pytest

from app.word.values import dates

DAY = datetime.date(2026, 4, 4)


@pytest.mark.parametrize(
    ("picture", "language", "written"),
    [
        ("d/M/yy", "en-GB", "4/4/26"),
        ("dd.MM.yyyy", "de-DE", "04.04.2026"),
        ("ddd, d MMM yyyy", "en-US", "Sat, 4 Apr 2026"),
        ("dddd d MMMM yyyy", "en-US", "Saturday 4 April 2026"),
        ("DD/MM/YYYY", "en-GB", "04/04/2026"),
        ("y yyy", "en-US", "26 2026"),
        ("d 'de' MMMM 'de' yyyy", "es-ES", "4 de abril de 2026"),
        ("d 'o''clock' MM", "en-US", "4 o'clock 04"),
        ("''yy", "en-US", "'26"),
        ("d 'days", "en-US", "4 days"),
        ("d MMMM yyyy", "pl-PL", "4 kwietnia 2026"),
        ("MMMM yyyy", "pl-PL", "kwiecie\u0144 2026"),
        ("d MMMM yyyy", "ru-RU", "4 \u0430\u043f\u0440\u0435\u043b\u044f 2026"),
        ("MMMM yyyy", "ru-RU", "\u0430\u043f\u0440\u0435\u043b\u044c 2026"),
        (
            "yyyy\u5e74M\u6708d\u65e5 dddd",
            "ja-JP",
            "2026\u5e744\u67084\u65e5 \u571f\u66dc\u65e5",
        ),
        ("d/M/yyyy h:mm:ss am/pm", "en-US", "4/4/2026 12:00:00 AM"),
        ("HH:m H hh s AM/PM", "en-US", "00:0 0 12 0 AM"),
        ("dddd d. MMMM yyyy", "fi-FI", "lauantai 4. huhtikuuta 2026"),
        ("dddd", "fi-FI", "lauantai"),
        ("dddd", "de-DE", "Samstag"),
        (
            "dddd d MMMM yyyy",
            "lv-LV",
            "sestdiena 4 apr\u012blis 2026",
        ),
        (None, "en-US", "4/4/26"),
        ("", "de-DE", "04.04.26"),
    ],
)
def test_writes_a_date_as_its_picture_and_language_say(
    picture: str | None, language: str, written: str
) -> None:
    """Checks the parts of a picture."""
    assert dates.write(DAY, picture, language) == written


@pytest.mark.parametrize(
    ("language", "month"),
    [
        (None, "April"),
        ("", "April"),
        ("xx-XX", "April"),
        ("x-none", "April"),
        ("../../secret", "April"),
        ("es-XX", "abril"),
        ("es-ES_tradnl", "abril"),
        ("sr-Latn-RS", "april"),
        ("zh-TW", "4\u6708"),
    ],
)
def test_chooses_the_language(language: str | None, month: str) -> None:
    """Checks unknown, missing and unusual language tags."""
    assert dates.write(DAY, "MMMM", language) == month


ANY_PICTURE = strategies.text("dDMyYhHmsaAp/'. -:x", max_size=30)


@given(
    strategies.dates(),
    ANY_PICTURE | strategies.text(max_size=30),
    strategies.sampled_from(["en-US", "ar-SA", "ja-JP"])
    | strategies.text(max_size=12),
)
def test_writes_any_date_with_any_picture(
    day: datetime.date, picture: str, language: str
) -> None:
    """Checks that no picture or language tag raises."""
    assert isinstance(dates.write(day, picture, language), str)


@pytest.mark.parametrize(
    ("picture", "language"),
    [
        ("ggge\u5e74M\u6708d\u65e5", "ja-JP"),
        ("gg yy", "ja-JP"),
        ("d MMMM bbbb", "th-TH"),
        ("e/M/d", "zh-TW"),
        ("M\u6708d\u65e5(aaa)", "ja-JP"),
        ("D MMMM BBBB", "th-TH"),
    ],
)
def test_keeps_the_whole_date_when_it_cannot_write_a_part(
    picture: str, language: str
) -> None:
    """Checks eras, Buddhist years and other calendar letters."""
    short = dates.write(DAY, None, language)

    assert dates.write(DAY, picture, language) == short


def test_writes_quoted_calendar_letters_as_text() -> None:
    """Checks that only unquoted letters stand for a part of the date."""
    assert dates.write(DAY, "d 'gab' am/pm", "en-US") == "4 gab AM"
