"""Reads the picture and language that each date is written with."""

import collections
import io
import zipfile

from lxml import etree
import pydantic

from app import errors
from app import shared_models
from app.word import markup
from app.word.fields import starts
from app.word.package import archive
from app.word.package import parts
from app.word.package import xml_reading
from app.word.places import places

MAX_PICTURE_LENGTH = 100
MAX_LANGUAGE_LENGTH = 35
MAX_STYLES = 2_000
# A name of 100 characters, which can grow when its case is folded.
_MAX_ID_LENGTH = 400


class DateStyle(pydantic.BaseModel, extra="forbid", frozen=True):
    """One way that one field's date is written."""

    field: str = pydantic.Field(max_length=_MAX_ID_LENGTH)
    picture: str | None = pydantic.Field(max_length=MAX_PICTURE_LENGTH)
    language: str | None = pydantic.Field(max_length=MAX_LANGUAGE_LENGTH)


class DateUse(DateStyle):
    """A style, how many places are written in it and what they hold."""

    place_count: int = pydantic.Field(ge=1)
    # What its places hold.
    start: starts.Start


def _value(node: etree._Element | None) -> str:
    return "" if node is None else node.get(f"{markup.WORD}val", "")


def _language(control: etree._Element, default: str | None) -> str | None:
    """Looks for the language of a date control.

    Returns:
        The control's own, else that of its text, else the document's.
    """
    lang = f"{markup.WORD}lang"
    own = control.find(f"{markup.WORD}sdtPr/{markup.WORD}date/{markup.WORD}lid")
    content = control.find(f"{markup.WORD}sdtContent")
    text = None if content is None else next(content.iter(lang), None)
    settings = control.find(f"{markup.WORD}sdtPr/{markup.WORD}rPr/{lang}")
    for found in (_value(own), _value(text), _value(settings)):
        if found and len(found) <= MAX_LANGUAGE_LENGTH:
            return found
    return default


def usable(picture: str | None) -> str | None:
    """Leaves out a date picture that is too long to use or to publish.

    Returns:
        The picture, or None.
    """
    if picture is None or len(picture) > MAX_PICTURE_LENGTH:
        return None
    return picture


def style(place: places.Place, default: str | None) -> DateStyle:
    """Describes how one date place is written.

    Args:
        place: A place filled from a date control.
        default: The language of the document, if it names one.

    Returns:
        The style.
    """
    return DateStyle(
        field=place.key,
        picture=usable(place.date_format),
        language=_language(place.element, default),
    )


class Tally:
    """Counts the date places of each style."""

    def __init__(self, default: str | None) -> None:
        """Sets the language of the document, if it names one."""
        self._default = default
        self._place_counts: collections.Counter[DateStyle] = (
            collections.Counter()
        )
        self._starts: dict[DateStyle, starts.Start] = {}

    def add(self, place: places.Place, start: starts.Start) -> None:
        """Counts a date place.

        Args:
            place: The place.
            start: What it holds.

        Raises:
            errors.RefusedError: The document has too many styles.
        """
        written = style(place, self._default)
        self._place_counts[written] += 1
        self._starts[written] = starts.merged(
            self._starts.get(written, start), start
        )
        if len(self._place_counts) > MAX_STYLES:
            raise errors.RefusedError(
                shared_models.ErrorCode.CONTENTS_TOO_LARGE,
                "The document writes its dates in too many ways. Give its "
                "date controls fewer formats, then upload it again.",
            )

    def spoil(self, field: str) -> None:
        """Records that the places of a field differ."""
        for written in self._starts:
            if written.field == field:
                self._starts[written] = starts.Start(
                    problem=starts.Problem.DIFFERS
                )

    def uses(self) -> list[DateUse]:
        """Lists what was counted.

        Returns:
            Each style and its number of places, in the order first seen.
        """
        return [
            DateUse(
                **found.model_dump(),
                place_count=count,
                start=self._starts[found],
            )
            for found, count in self._place_counts.items()
        ]


def document_language(content: bytes) -> str | None:
    """Reads the default language of a document that has been checked.

    Args:
        content: The file.

    Returns:
        The language of its styles, or None if they name none.
    """
    with zipfile.ZipFile(io.BytesIO(content)) as zipped:
        package = archive.Archive(zipped)
        main = parts.main_part(package, parts.content_types(package))
        name = parts.styles_part(package, main)
        if name is None or package.size(name) > xml_reading.MAX_XML_BYTES:
            return None
        try:
            root = xml_reading.parse(package.read(name))
        except errors.RefusedError:
            return None
    default = root.find(
        f"{markup.WORD}docDefaults/{markup.WORD}rPrDefault/"
        f"{markup.WORD}rPr/{markup.WORD}lang"
    )
    found = _value(default)
    return found if 0 < len(found) <= MAX_LANGUAGE_LENGTH else None
