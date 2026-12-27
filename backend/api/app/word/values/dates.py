"""Writes a date as a Word date picture says, in a language."""

import datetime
import re

import babel
from babel import dates as babel_dates

_US_ENGLISH = babel.Locale("en", "US")
_LANGUAGE = re.compile("[A-Za-z]{2,3}([-_][A-Za-z0-9]+)*")
# Quoted text, a run of one letter, a day period or any other character.
_PIECE = re.compile(
    "''|'(?P<quoted>(?:[^']|'')*)'?|(?P<period>am/pm|AM/PM)"
    "|(?P<letters>([dDMyYhHms])\\4*)|.",
    re.DOTALL,
)
# They stand for eras, years of other calendars and weekdays of East Asian
# pictures, none of which is written here.
_UNWRITABLE = frozenset("abegABEG")
# A date has no time, so a picture's time parts show midnight.
_MIDNIGHT = {"h": "12", "H": "0", "m": "0", "s": "0"}


def _locale(language: str) -> babel.Locale:
    """Finds the language data of a tag such as `pl-PL`.

    Returns:
        The data of the tag, else of its language alone, else US English.
    """
    if not _LANGUAGE.fullmatch(language):
        return _US_ENGLISH
    tag = language.replace("_", "-")
    for name in (tag, tag.partition("-")[0]):
        try:
            return babel.Locale.parse(name, sep="-")
        except babel.UnknownLocaleError, ValueError:
            pass
    return _US_ENGLISH


def _weekday(count: int, locale: babel.Locale) -> str:
    """Picks the form of a weekday's name that a full date of a language has.

    Finnish, for one, writes a name on its own there, and has another form for
    "on Monday".

    Returns:
        Babel's pattern for the abbreviated or the full name.
    """
    letter = "c" if "cccc" in locale.date_formats["full"].pattern else "E"
    return letter * max(count, 3)


def _pattern(
    letter: str, count: int, locale: babel.Locale, *, names_day: bool
) -> str:
    """Turns a run of date letters into Babel's pattern.

    Returns:
        The pattern.
    """
    match letter:
        case "d" | "D":
            count = min(count, 4)
            return "d" * count if count < 3 else _weekday(count, locale)
        case "y" | "Y":
            return "yy" if count <= 2 else "yyyy"
        case _:
            count = min(count, 4)
            # Without a day, languages such as Polish use another month form.
            return ("M" if names_day or count < 3 else "L") * count


def _letters(
    day: datetime.date, run: str, locale: babel.Locale, *, names_day: bool
) -> str:
    letter = run[0]
    if letter in "hHms":
        return _MIDNIGHT[letter].zfill(min(len(run), 2))
    pattern = _pattern(letter, len(run), locale, names_day=names_day)
    return babel_dates.format_date(day, pattern, locale=locale)


def _piece(
    day: datetime.date,
    piece: re.Match[str],
    locale: babel.Locale,
    *,
    names_day: bool,
) -> str:
    if piece["letters"]:
        return _letters(day, piece["letters"], locale, names_day=names_day)
    if piece["period"]:
        return babel_dates.format_time(datetime.time(), "a", locale=locale)
    if piece["quoted"] is not None:
        return piece["quoted"].replace("''", "'")
    return "'" if piece[0] == "''" else piece[0]


def write(day: datetime.date, picture: str | None, language: str | None) -> str:
    """Writes a date for one place in a document.

    Args:
        day: The date.
        picture: Word's date picture, such as `d MMMM yyyy`, or None for the
            short format of the language, which a picture that cannot be
            written in full gets too.
        language: A tag such as `en-GB`, or None for US English.

    Returns:
        The date as text.
    """
    locale = _locale(language or "")
    pieces = list(_PIECE.finditer(picture or ""))
    if not pieces or any(piece[0] in _UNWRITABLE for piece in pieces):
        return babel_dates.format_date(day, "short", locale=locale)
    # One or two d's are the day of the month, and more name the weekday.
    names_day = any(
        (piece["letters"] or "").lower() in ("d", "dd") for piece in pieces
    )
    return "".join(
        _piece(day, piece, locale, names_day=names_day) for piece in pieces
    )
