"""Lists a document's fields, one for each name."""

import collections
from collections.abc import Sequence
import dataclasses

from lxml import etree

from app import errors
from app import shared_models
from app.word.fields import date_styles
from app.word.fields import left_names
from app.word.fields import left_reading
from app.word.fields import notices
from app.word.fields import starts
from app.word.places import names
from app.word.places import place_finder
from app.word.places import places

MAX_FIELDS = 500
# The list options of all fields together, so that answers stay small.
MAX_OPTIONS = 20_000
MAX_NOTICES = 50
# Titles that the label of one field shows.
MAX_TITLES = 3
# What all fields of one template start with, so that answers stay small.
MAX_STARTS_LENGTH = 200_000
_TOO_MANY_FIELDS = (
    shared_models.ErrorCode.CONTENTS_TOO_LARGE,
    (
        f"The document has more than {MAX_FIELDS} fields. Split it into "
        "smaller documents, then upload them."
    ),
)
_TOO_MANY_OPTIONS = (
    shared_models.ErrorCode.CONTENTS_TOO_LARGE,
    (
        f"The document's lists have more than {MAX_OPTIONS:,} list options in "
        "all. Shorten the lists, or split the document into smaller ones, then "
        "upload it again."
    ),
)


@dataclasses.dataclass(frozen=True)
class Scan:
    """The fields and notices of a document."""

    fields: list[shared_models.TemplateField]
    notices: list[shared_models.Notice]
    # How many places each field fills, counting both forms of a text box.
    place_counts: dict[str, int]
    dates: list[date_styles.DateUse]
    # The fields whose controls have different titles.
    differing_titles: list[str]


@dataclasses.dataclass
class _LeftOut:
    """What cannot be filled, without repeats, up to what notices show."""

    items: dict[places.Skipped, None] = dataclasses.field(default_factory=dict)
    codes: set[shared_models.NoticeCode] = dataclasses.field(
        default_factory=set
    )

    def add(self, skipped: places.Skipped) -> None:
        """Takes in one item."""
        self.codes.add(skipped.code)
        if len(self.items) < MAX_NOTICES:
            self.items[skipped] = None


class _Titles:
    """The first few different titles of one field's controls."""

    def __init__(self) -> None:
        """Starts with none."""
        # Where each title first stands, and how it is written there.
        self._first: dict[str, tuple[int, str]] = {}

    def add(self, place: places.Place) -> None:
        """Takes in the title of a place, if it has one."""
        if not place.titled:
            return
        key = names.key(place.label)
        found = (place.position, place.label)
        self._first[key] = min(found, self._first.get(key, found))
        if len(self._first) > MAX_TITLES:
            del self._first[max(self._first, key=self._first.__getitem__)]

    def listed(self) -> list[str]:
        """Lists the titles.

        Returns:
            Each one, in the order of the document.
        """
        return [title for _, title in sorted(self._first.values())]


class _Field:
    """Merges the places that share one key, in whatever order they come."""

    def __init__(self, place: places.Place, start: starts.Start | None) -> None:
        self.start = start or starts.Start()
        self.first = place
        self.titles = _Titles()
        self.titles.add(place)
        self.count = 1
        # Markers are written over, so only a control stays in a filled copy.
        self.in_control = not place.slices
        self.allows_other = place.allows_other
        self.states = {place.checked}

    def add(self, place: places.Place, start: starts.Start | None) -> None:
        """Counts another place.

        Raises:
            errors.RefusedError: The place cannot take the same value.
        """
        if place.kind is not self.first.kind or sorted(place.options) != sorted(
            self.first.options
        ):
            raise errors.RefusedError(
                shared_models.ErrorCode.FIELD_CONFLICT,
                notices.conflict(self.first.label),
            )
        self.count += 1
        self.in_control = self.in_control or not place.slices
        self.states.add(place.checked)
        self.add_start(start)
        # A value can be typed freely only where every place allows it.
        self.allows_other = self.allows_other and place.allows_other
        self.titles.add(place)
        if place.position < self.first.position:
            self.first = place

    def add_start(self, start: starts.Start | None) -> None:
        """Takes in what another place holds, unless it is a checkbox."""
        self.start = starts.merged(self.start, start or starts.Start())

    @property
    def label(self) -> str:
        """What people see it called."""
        return " / ".join(self.titles.listed()) or self.first.label

    @property
    def has_differing_checkboxes(self) -> bool:
        """Whether some of its boxes are ticked and others are not."""
        return len(self.states) > 1

    def build(self, start: str) -> shared_models.TemplateField:
        """Describes the field as the API does.

        Args:
            start: What it starts with, unless it is a checkbox or a date.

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
            extra = {
                "checked": self.states == {True},
                "differs": self.has_differing_checkboxes,
            }
        elif first.kind is places.Kind.DATE:
            extra = {"date_format": date_styles.usable(first.date_format)}
        elif first.kind is places.Kind.CHOICE:
            extra = {
                "start": start,
                "allows_other": self.allows_other,
                "options": [
                    {"label": label, "value": value}
                    for label, value in first.options
                ],
            }
        else:
            extra = {"start": start}
        return shared_models.TemplateField.model_validate(common | extra)


def _check_filled_copy(
    found_fields: dict[str, _Field], boxes: set[str]
) -> None:
    """Checks the fields that a filled copy of the document would have.

    Args:
        found_fields: The fields of the document.
        boxes: The key of each box with markers, which is a text field there.

    Raises:
        errors.RefusedError: The filled copy could not be uploaded.
    """
    for key in boxes & found_fields.keys():
        first = found_fields[key].first
        if first.kind is not places.Kind.TEXT:
            raise errors.RefusedError(
                shared_models.ErrorCode.FIELD_CONFLICT,
                notices.conflict(first.label),
            )
    kept = {key for key, field in found_fields.items() if field.in_control}
    if len(kept | boxes) > MAX_FIELDS:
        raise errors.RefusedError(*_TOO_MANY_FIELDS)


def _start(place: places.Place) -> starts.Start | None:
    """Reads what a place holds, if it decides how its field starts.

    Returns:
        None for a checkbox, which has a state of its own.
    """
    if place.kind is places.Kind.CHECKBOX:
        return None
    return starts.read(place)


def _within_room(ordered: Sequence[_Field]) -> list[starts.Start]:
    """Empties the starts that would be too much text for one template.

    Returns:
        The start of each field. A date is decided later.
    """
    used = 0
    kept: list[starts.Start] = []
    for field in ordered:
        start = field.start
        if field.first.kind is places.Kind.DATE:
            start = starts.Start()
        elif used + len(start.value) > MAX_STARTS_LENGTH:
            start = starts.Start(problem=starts.Problem.TOO_MUCH)
        used += len(start.value)
        kept.append(start)
    return kept


def _to_check(field: _Field, start: starts.Start) -> list[shared_models.Notice]:
    found: list[shared_models.Notice] = []
    titles = field.titles.listed()
    if len(titles) > 1:
        found.append(notices.differing_titles(titles))
    if field.has_differing_checkboxes:
        found.append(notices.differing_checkboxes(field.label))
    elif start.problem and len(titles) <= 1:
        found.append(notices.starts_empty(field.label, start.problem))
    return found


def arrange(
    to_check: list[shared_models.Notice], left_out: list[shared_models.Notice]
) -> list[shared_models.Notice]:
    """Limits the notices, with those to check first.

    They take over half of the room only when the others leave it free.

    Returns:
        The notices to publish.
    """
    room = max(MAX_NOTICES // 2, MAX_NOTICES - len(left_out))
    return (to_check[:room] + left_out)[:MAX_NOTICES]


def _new_field(
    found_fields: dict[str, _Field],
    place: places.Place,
    start: starts.Start | None,
) -> _Field:
    """Starts the field of a key that no earlier place had.

    Returns:
        The field.

    Raises:
        errors.RefusedError: There are too many fields, or too many options in
            their lists.
    """
    if len(found_fields) == MAX_FIELDS:
        raise errors.RefusedError(*_TOO_MANY_FIELDS)
    if place.options:
        listed = sum(len(f.first.options) for f in found_fields.values())
        if listed + len(place.options) > MAX_OPTIONS:
            raise errors.RefusedError(*_TOO_MANY_OPTIONS)
    return _Field(place, start)


def _merge(
    found_fields: dict[str, _Field],
    place: places.Place,
    start: starts.Start | None,
) -> None:
    """Adds a place to the field of its key.

    Raises:
        errors.RefusedError: The place conflicts with its field, or there are
            too many fields or options.
    """
    if place.key in found_fields:
        found_fields[place.key].add(place, start)
    else:
        found_fields[place.key] = _new_field(found_fields, place, start)


@dataclasses.dataclass
class _Copies:
    """The places in the second saved form of text boxes, by their keys."""

    counts: collections.Counter[str] = dataclasses.field(
        default_factory=collections.Counter
    )
    held: dict[str, starts.Start] = dataclasses.field(default_factory=dict)
    kinds: dict[str, set[places.Kind]] = dataclasses.field(default_factory=dict)

    def add(self, place: places.Place, start: starts.Start | None) -> None:
        """Counts a copy, and keeps what it holds."""
        key = place.key
        self.counts[key] += 1
        self.kinds.setdefault(key, set()).add(place.kind)
        if start is not None:
            held = self.held.get(key, start)
            self.held[key] = starts.merged(held, start)


def _take(
    found_fields: dict[str, _Field],
    place: places.Place,
    dates: date_styles.Tally,
    copies: _Copies,
) -> None:
    """Counts one place towards its field, and a date towards its style.

    Raises:
        errors.RefusedError: The place conflicts with its field, or there are
            too many fields, options or date styles.
    """
    start = _start(place)
    if place.kind is places.Kind.DATE and start is not None:
        dates.add(place, start)
    if place.second_form:
        copies.add(place, start)
    else:
        _merge(found_fields, place, start)


def _compare_forms(
    found_fields: dict[str, _Field], copies: _Copies, dates: date_styles.Tally
) -> None:
    """Empties the start of a field whose second form says something else.

    That form must not keep its text beside a start that is sent back. A
    checkbox has no start to empty.
    """
    for key, kinds in copies.kinds.items():
        field = found_fields.get(key)
        if field is None or field.first.kind is places.Kind.CHECKBOX:
            continue
        if kinds == {field.first.kind}:
            field.add_start(copies.held[key])
            continue
        field.add_start(starts.Start(problem=starts.Problem.DIFFERS))
        if field.first.kind is places.Kind.DATE:
            dates.spoil(key)


def _filled(
    found_fields: dict[str, _Field], in_controls: Sequence[places.Place]
) -> dict[etree._Element, bool]:
    """Finds the controls that filling writes into, among those given.

    Args:
        found_fields: The fields of the document.
        in_controls: The places of controls that hold something to report,
            also in second forms.

    Returns:
        Each control, and whether it is left as it is when the answer is the
        text that its field starts with.
    """
    filled: dict[etree._Element, bool] = {}
    for place in in_controls:
        field = found_fields.get(place.key)
        if field is not None and field.first.kind is place.kind:
            filled[place.element] = bool(field.start.value)
    return filled


def _described(
    ordered: Sequence[_Field],
) -> tuple[list[shared_models.TemplateField], list[shared_models.Notice]]:
    """Describes each field, and says which may need a change.

    Returns:
        The fields, and the notices about those to check.
    """
    described: list[shared_models.TemplateField] = []
    to_check: list[shared_models.Notice] = []
    for field, start in zip(ordered, _within_room(ordered), strict=True):
        described.append(field.build(start.value))
        to_check += _to_check(field, start)
    return described, to_check


def scan(
    parts: Sequence[etree._Element],
    language: str | None = None,
    left: left_reading.Reading | None = None,
) -> Scan:
    """Lists the fields of a document.

    Args:
        parts: The roots of the parts that can hold fields.
        language: The default language of the document.
        left: The names that stay as they are, found while opening the
            document.

    Returns:
        The fields, in the order they first appear, and the notices.

    Raises:
        errors.RefusedError: The fields conflict, are too many or are missing,
            here or in a filled copy, or their lists have too many options.
    """
    found_fields: dict[str, _Field] = {}
    left = left or left_reading.Reading()
    left_out = _LeftOut()
    copies = _Copies()
    dates = date_styles.Tally(language)
    boxes: set[str] = set()
    in_controls: list[places.Place] = []
    holds_reportable = left.reportable()
    for found in place_finder.find(parts):
        if isinstance(found, places.BoxWithMarkers):
            # A box with nothing to match by is a field of its own.
            boxes.add(found.key or f"box:{len(boxes)}")
            continue
        if isinstance(found, places.WithoutSettings):
            left.names.add(left_names.Where.CONTROL, found.words)
            continue
        if isinstance(found, places.Skipped):
            left_out.add(found)
            continue
        _take(found_fields, found, dates, copies)
        if not found.slices and holds_reportable(found.element):
            in_controls.append(found)
    _compare_forms(found_fields, copies, dates)
    groups = left.groups(_filled(found_fields, in_controls))
    if not found_fields:
        raise errors.RefusedError(
            shared_models.ErrorCode.NO_FIELDS,
            notices.no_fields(left_out.codes, [g.where for g in groups]),
        )
    _check_filled_copy(found_fields, boxes)
    ordered = sorted(found_fields.values(), key=lambda f: f.first.position)
    described, to_check = _described(ordered)
    others = [notices.left(group) for group in groups]
    others += [notices.notice(skipped) for skipped in left_out.items]
    return Scan(
        described,
        arrange(to_check, others),
        {
            key: field.count + copies.counts[key]
            for key, field in found_fields.items()
        },
        dates.uses(),
        [
            key
            for key, field in found_fields.items()
            if len(field.titles.listed()) > 1
        ],
    )
