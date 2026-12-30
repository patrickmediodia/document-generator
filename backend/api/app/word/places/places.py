"""Describes places to fill, what cannot be filled and what becomes a field."""

from collections.abc import Sequence
import dataclasses
import enum
from typing import NamedTuple

from lxml import etree

from app import shared_models


class Kind(enum.StrEnum):
    """The published field types."""

    TEXT = "text"
    DATE = "date"
    CHOICE = "choice"
    CHECKBOX = "checkbox"


class Slice(NamedTuple):
    """The part of one element's text that a marker covers."""

    element: etree._Element
    start: int
    end: int


@dataclasses.dataclass(frozen=True, slots=True)
class Place:
    """One place in the document that a field's value fills."""

    key: str
    kind: Kind
    label: str
    element: etree._Element
    # A place filled from a control whose title is the label.
    titled: bool = False
    # What a marker covers, in order. A control has none.
    slices: Sequence[Slice] = ()
    # Where the place starts, counting every element of the parts.
    position: int = 0
    date_format: str | None = None
    options: tuple[tuple[str, str], ...] = ()
    allows_other: bool = False
    # Whether the document has a checkbox ticked.
    checked: bool = False
    # A copy in the second saved form of a text box, which is not listed.
    second_form: bool = False


@dataclasses.dataclass(frozen=True, slots=True)
class BoxWithMarkers:
    """A rich text box, which is a text field once nothing is left in it.

    A filled copy has no markers, so there the box itself is the field.
    """

    # Empty if the box has nothing to match by.
    key: str


@dataclasses.dataclass(frozen=True)
class WithoutSettings:
    """A control without settings, which has words that stay as they are."""

    words: str


@dataclasses.dataclass(frozen=True)
class Skipped:
    """Something that cannot be filled."""

    code: shared_models.NoticeCode
    text: str
    # A check box that holds more than its symbol, which filling would delete.
    holds_words: bool = False
