"""Lists a document's fields, one for each name."""

import collections
from collections.abc import Sequence
import dataclasses

from lxml import etree

from app import api_models
from app import errors
from app.word import date_styles
from app.word import notices
from app.word import place_finder
from app.word import places

MAX_FIELDS = 500
MAX_NOTICES = 50


@dataclasses.dataclass(frozen=True)
class Scan:
    """The fields and notices of a document."""

    fields: list[api_models.TemplateField]
    notices: list[api_models.Notice]
    # How many places each field fills, counting both forms of a text box.
    place_counts: dict[str, int]
    dates: list[date_styles.DateUse]


class _Field:
    """Merges the places that share one key, in whatever order they come."""

    def __init__(self, place: places.Place) -> None:
        self.first = place
        self.titled = place if place.titled else None
        self.count = 1
        self.allows_other = place.allows_other
        self.states = {place.checked}

    def add(self, place: places.Place) -> None:
        """Counts another place.

        Raises:
            errors.RefusedError: The place cannot take the same value.
        """
        if place.kind is not self.first.kind or sorted(place.options) != sorted(
            self.first.options
        ):
            raise errors.RefusedError(
                api_models.ErrorCode.FIELD_CONFLICT,
                notices.conflict(self.first.label),
            )
        self.count += 1
        self.states.add(place.checked)
        # A value can be typed freely only where every place allows it.
        self.allows_other = self.allows_other and place.allows_other
        if place.titled and (
            self.titled is None or place.position < self.titled.position
        ):
            self.titled = place
        if place.position < self.first.position:
            self.first = place

    @property
    def label(self) -> str:
        """What people see it called."""
        return (self.titled or self.first).label

    @property
    def has_differing_checkboxes(self) -> bool:
        """Whether some of its boxes are ticked and others are not."""
        return len(self.states) > 1

    def build(self) -> api_models.TemplateField:
        """Describes the field as the API does.

        Returns:
            The published field.
        """
        first = self.first
        common = {
            "id": first.key,
            "label": self.label,
            "occurrences": self.count,
            "type": first.kind.value,
        }
        extra: dict[str, object] = {}
        if first.kind is places.Kind.CHECKBOX:
            # One answer fills every box, so it starts ticked only if all are.
            extra = {"checked": self.states == {True}}
        elif first.kind is places.Kind.DATE:
            extra = {"date_format": first.date_format}
        elif first.kind is places.Kind.CHOICE:
            extra = {
                "allows_other": self.allows_other,
                "options": [
                    {"label": label, "value": value}
                    for label, value in first.options
                ],
            }
        return api_models.TemplateField.model_validate(common | extra)


def _merge(found_fields: dict[str, _Field], place: places.Place) -> None:
    """Adds a place to the field of its key.

    Raises:
        errors.RefusedError: The place conflicts with its field, or there are
            too many fields.
    """
    if place.key in found_fields:
        found_fields[place.key].add(place)
    elif len(found_fields) == MAX_FIELDS:
        raise errors.RefusedError(
            api_models.ErrorCode.CONTENTS_TOO_LARGE,
            f"The document has more than {MAX_FIELDS} fields. Split it "
            "into smaller documents, then upload them.",
        )
    else:
        found_fields[place.key] = _Field(place)


def scan(parts: Sequence[etree._Element], language: str | None = None) -> Scan:
    """Lists the fields of a document.

    Args:
        parts: The roots of the parts that can hold fields.
        language: The default language of the document.

    Returns:
        The fields, in the order they first appear, and the notices.

    Raises:
        errors.RefusedError: The fields conflict, are too many or are missing.
    """
    found_fields: dict[str, _Field] = {}
    left_out: dict[places.Skipped, None] = {}
    skipped_codes: set[api_models.NoticeCode] = set()
    copies: collections.Counter[str] = collections.Counter()
    dates = date_styles.Tally(language)
    for found in place_finder.find(parts):
        if isinstance(found, places.Place) and found.kind is places.Kind.DATE:
            dates.add(found)
        if isinstance(found, places.Place) and found.second_form:
            copies[found.key] += 1
        elif isinstance(found, places.Skipped):
            skipped_codes.add(found.code)
            if len(left_out) < MAX_NOTICES:
                left_out[found] = None
        else:
            _merge(found_fields, found)
    if not found_fields:
        raise errors.RefusedError(
            api_models.ErrorCode.NO_FIELDS,
            notices.no_fields(skipped_codes),
        )
    ordered = sorted(found_fields.values(), key=lambda f: f.first.position)
    differing = [
        notices.differing_checkboxes(field.label)
        for field in ordered
        if field.has_differing_checkboxes
    ]
    others = [notices.notice(skipped) for skipped in left_out]
    # Boxes to check come first. They take over half of the room only when the
    # other notices leave it free.
    room = max(MAX_NOTICES // 2, MAX_NOTICES - len(others))
    return Scan(
        [field.build() for field in ordered],
        (differing[:room] + others)[:MAX_NOTICES],
        {key: field.count + copies[key] for key, field in found_fields.items()},
        dates.uses(),
    )
