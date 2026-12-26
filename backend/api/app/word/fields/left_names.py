"""Collects, counts and groups the names that stay, by kind of place."""

from collections.abc import Iterator
import enum
from typing import NamedTuple

from app.word.fields import markers

MAX_QUOTED = 5
# Names counted of one kind, so that a document cannot make the app keep many.
MAX_COUNTED = 1_000
# Longer than what a notice quotes of a name.
_KEPT_LENGTH = 100


class Where(enum.Enum):
    """The kinds of place, in the order that their notices come."""

    LINK = enum.auto()
    # A link that filling keeps only with the text that a control started with.
    KEPT_LINK = enum.auto()
    COMMENT = enum.auto()
    PICTURE = enum.auto()
    PROPERTY = enum.auto()
    INSTRUCTION = enum.auto()
    FIELD = enum.auto()
    CONTROL = enum.auto()


class Group(NamedTuple):
    """What was found in one kind of place."""

    where: Where
    # The first few names, as they are written.
    names: list[str]
    # How many more there are, and whether the count stopped short of them.
    more: int
    is_over: bool


class LeftNames:
    """The names and fields found so far, without copies."""

    def __init__(self) -> None:
        """Starts with nothing found."""
        # What is quoted of each name, by what tells the names apart.
        self._found: dict[Where, dict[str, str]] = {}

    def add(self, where: Where, text: str, key: str | None = None) -> None:
        """Takes in one name, field or control.

        Args:
            where: The kind of place.
            text: What a notice can quote of it.
            key: What tells it from the others, if not its text.
        """
        kept = text[: _KEPT_LENGTH + 1]
        found = self._found.setdefault(where, {})
        if len(found) <= MAX_COUNTED:
            found.setdefault(
                kept if key is None else key,
                kept if len(found) < MAX_QUOTED else "",
            )

    def add_markers(self, where: Where, text: str) -> None:
        """Takes in each `{{name}}` of a text."""
        for marker in markers.read(text):
            self.add(where, marker.name, marker.key)

    def groups(self) -> Iterator[Group]:
        """Puts together what was found.

        Yields:
            Each kind of place that something was found in, in order.
        """
        for where in Where:
            if found := self._found.get(where):
                yield Group(
                    where,
                    list(found.values())[:MAX_QUOTED],
                    max(min(len(found), MAX_COUNTED) - MAX_QUOTED, 0),
                    len(found) > MAX_COUNTED,
                )
