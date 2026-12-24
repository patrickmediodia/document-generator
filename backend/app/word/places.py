"""Describes a place that a value fills, or content that none can fill."""

from collections.abc import Sequence
import dataclasses
import enum

from lxml import etree

from app import api_models


class Kind(enum.StrEnum):
    """The published field types."""

    TEXT = "text"
    DATE = "date"
    CHOICE = "choice"
    CHECKBOX = "checkbox"


@dataclasses.dataclass(frozen=True)
class Place:
    """One place in the document that a field's value fills."""

    key: str
    kind: Kind
    label: str
    element: etree._Element
    # A place filled from a control whose title is the label.
    titled: bool = False
    # The characters of a marker within the text of `texts`.
    texts: Sequence[etree._Element] = ()
    span: tuple[int, int] = (0, 0)
    # Where the place starts, counting every element of the parts.
    position: int = 0
    date_format: str | None = None
    options: tuple[tuple[str, str], ...] = ()
    allows_other: bool = False


@dataclasses.dataclass(frozen=True)
class Skipped:
    """Something that cannot be filled."""

    code: api_models.NoticeCode
    text: str
