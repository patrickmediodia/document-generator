"""Finds the fillable fields in WordprocessingML parts.

`locate` reports every place a value goes, so the same walk serves both
listing fields and filling them.
"""

import bisect
from collections.abc import Collection, Iterator, Sequence
import dataclasses
import enum
import itertools
import re

from lxml import etree

from app import api_models
from app import errors
from app.word import markup

_W14 = "{http://schemas.microsoft.com/office/word/2010/wordml}"
_W15 = "{http://schemas.microsoft.com/office/word/2012/wordml}"
_P = f"{markup.WORD}p"
_SDT = f"{markup.WORD}sdt"
_T = f"{markup.WORD}t"
_CHOICE = f"{markup.COMPATIBILITY}Choice"
_FALLBACK = f"{markup.COMPATIBILITY}Fallback"


class _Fixed(enum.IntEnum):
    """How much of the surrounding content the author fixed."""

    NOTHING = 0
    # A group fixes its text, while each control in it keeps its own lock.
    TEXT = 1
    EVERYTHING = 2


class Kind(enum.StrEnum):
    """The published field types."""

    TEXT = "text"
    DATE = "date"
    CHOICE = "choice"
    CHECKBOX = "checkbox"


_MARKER = re.compile(r"(?<!\{)\{\{([^{}\t\n]*)\}\}(?!\})")
MAX_FIELDS = 500
MAX_NOTICES = 50
_QUOTE_LENGTH = 60
# Text that a marker's name cannot contain.
_BREAKS = {
    f"{markup.WORD}tab": "\t",
    f"{markup.WORD}br": "\n",
    f"{markup.WORD}cr": "\n",
}
# Characters that Word saves as elements and a name can contain.
_CHARACTERS = {f"{markup.WORD}noBreakHyphen": "-"}
_PROPERTIES = (
    f"{markup.WORD}pPr",
    f"{markup.WORD}rPr",
    f"{markup.WORD}sdtPr",
    f"{markup.WORD}sdtEndPr",
)
_NOTICES = {
    api_models.NoticeCode.MALFORMED_MARKER: (
        "Text that looks like a field was left as it is: {0}. Write it as "
        "{{{{name}}}} within one line, with a name of up to 100 characters."
    ),
    api_models.NoticeCode.UNSUPPORTED_CONTROL: (
        "A control that cannot be filled was left out: {0}. Use a text, date, "
        "dropdown, combo box or checkbox control instead."
    ),
    api_models.NoticeCode.LOCKED_CONTENT: (
        "Locked content was left as it is: {0}. To fill it, unlock it in Word "
        "and upload the document again."
    ),
}
# Controls that only wrap other content.
_CONTAINERS = (
    f"{markup.WORD}docPartObj",
    f"{markup.WORD}docPartList",
    f"{markup.WORD}citation",
    f"{markup.WORD}bibliography",
    f"{markup.WORD}equation",
    f"{_W15}repeatingSectionItem",
)
_UNSUPPORTED = (f"{markup.WORD}picture", f"{_W15}repeatingSection")
_LOCKS = ("contentLocked", "sdtContentLocked")
# Content that a plain text value cannot replace.
_OBJECTS = (
    f"{markup.WORD}tbl",
    f"{markup.WORD}drawing",
    f"{markup.WORD}pict",
    f"{markup.WORD}object",
)
_REMOVED = (f"{markup.WORD}del", f"{markup.WORD}moveFrom")
# Elements whose content is not part of the document's text.
_IGNORED = frozenset(_REMOVED + _PROPERTIES)
MAX_NAME_LENGTH = 100
_CONTROL_TYPES = {
    f"{markup.WORD}text": Kind.TEXT,
    f"{markup.WORD}date": Kind.DATE,
    f"{markup.WORD}dropDownList": Kind.CHOICE,
    f"{markup.WORD}comboBox": Kind.CHOICE,
    f"{_W14}checkbox": Kind.CHECKBOX,
}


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


@dataclasses.dataclass(frozen=True)
class Scan:
    """The fields and notices of a document."""

    fields: list[api_models.TemplateField]
    notices: list[api_models.Notice]


def _key(name: str) -> str:
    """Normalizes a name for matching.

    Returns:
        The name without underscores, extra spaces or case.
    """
    return " ".join(name.replace("_", " ").split()).casefold()


def _label(name: str) -> str:
    """Turns a tag or marker name into a label.

    Returns:
        The label.
    """
    text = " ".join(name.replace("_", " ").split())
    return text[:1].upper() + text[1:]


def _valid_name(name: str) -> str:
    """Checks a tag, title or marker name.

    Returns:
        The name with single spaces, or an empty string if it cannot be one.
    """
    if any(mark in name for mark in "{}\t\n\r"):
        return ""
    name = " ".join(name.split())
    return name if len(name) <= MAX_NAME_LENGTH else ""


def _value(node: etree._Element, name: str = "val") -> str:
    return node.get(f"{markup.WORD}{name}", "")


def _text(node: etree._Element) -> str:
    return "".join(run.text or "" for run in node.iter(f"{markup.WORD}t"))


def _options(
    choice: etree._Element, prompt: str | None
) -> tuple[tuple[str, str], ...]:
    """Reads the items of a list, leaving out empty ones and the prompt.

    Returns:
        The label and value of each item.
    """
    options: list[tuple[str, str]] = []
    for item in choice.iter(f"{markup.WORD}listItem"):
        value = _value(item, "value")
        label = _value(item, "displayText") or value
        if value and label != prompt:
            options.append((label, value))
    return tuple(options)


def _deleted(content: etree._Element) -> bool:
    """Checks whether tracked changes removed every run of some content.

    Content with controls of its own is judged control by control.

    Returns:
        True if nothing is left.
    """
    if next(content.iter(_SDT), None) is not None:
        return False
    removed = False
    walker = etree.iterwalk(
        content, events=("start",), tag=(*_REMOVED, f"{markup.WORD}r")
    )
    for _, node in walker:
        if node.tag not in _REMOVED:
            return False
        # Skipping what it holds counts each removed run once.
        walker.skip_subtree()
        removed = (
            removed or next(node.iter(f"{markup.WORD}r"), None) is not None
        )
    return removed


def _quote(text: str) -> str:
    text = " ".join(text.split())
    if not text:
        return "an item with no name"
    if len(text) > _QUOTE_LENGTH:
        text = f"{text[: _QUOTE_LENGTH - 1]}\u2026"
    return f"\u201c{text}\u201d"


def _names(values: dict[str, str]) -> tuple[str, str]:
    """Reads a control's tag and title.

    Returns:
        The name the control matches by, and its title.
    """
    title = _valid_name(values.get(f"{markup.WORD}alias", ""))
    tag = _valid_name(values.get(f"{markup.WORD}tag", ""))
    # A tag of only underscores has nothing to match by.
    return tag if _key(tag) else title, title


def _holds_fields(content: etree._Element) -> bool:
    """Checks whether content has controls or markers of its own.

    Returns:
        True if it does.
    """
    text: list[str] = []
    for node in content.iter(f"{markup.WORD}sdt", f"{markup.WORD}t"):
        if node.tag == f"{markup.WORD}sdt":
            return True
        text.append(node.text or "")
    joined = "".join(text)
    return "{{" in joined or "}}" in joined


def _plain(content: etree._Element) -> bool:
    """Checks whether content is at most one paragraph of text.

    Returns:
        True if it is.
    """
    paragraphs = content.iter(f"{markup.WORD}p")
    next(paragraphs, None)
    return (
        next(paragraphs, None) is None
        and next(content.iter(*_OBJECTS), None) is None
    )


def _control_place(
    node: etree._Element,
    properties: etree._Element,
    content: etree._Element,
) -> Place:
    """Describes the place a control fills.

    Returns:
        The place, with an empty key if the control has no name.
    """
    kind_node = next(
        (child for child in properties if child.tag in _CONTROL_TYPES), None
    )
    kind = Kind.TEXT
    if kind_node is not None:
        kind = _CONTROL_TYPES[str(kind_node.tag)]
    values = {str(child.tag): _value(child) for child in properties}
    name, title = _names(values)
    date_format = None
    options: tuple[tuple[str, str], ...] = ()
    if kind_node is not None and kind is Kind.DATE:
        format_node = kind_node.find(f"{markup.WORD}dateFormat")
        if format_node is not None:
            date_format = _value(format_node) or None
    elif kind_node is not None and kind is Kind.CHOICE:
        showing = properties.find(f"{markup.WORD}showingPlcHdr") is not None
        options = _options(kind_node, _text(content) if showing else None)
    return Place(
        key=f"name:{_key(name)}" if _key(name) else "",
        kind=kind,
        label=title or _label(name),
        element=node,
        titled=bool(title),
        date_format=date_format,
        options=options,
        allows_other=(
            kind_node is not None and kind_node.tag == f"{markup.WORD}comboBox"
        ),
    )


@dataclasses.dataclass(frozen=True, slots=True)
class _Run:
    """A piece of a paragraph's text."""

    position: int
    element: etree._Element
    text: str
    fixed: bool


class _Walker:
    """Walks parts in document order, collecting marker text by paragraph."""

    def __init__(self) -> None:
        self._position = 0
        self._unnamed = 0

    def _paragraph(
        self, node: etree._Element, fixed: _Fixed
    ) -> Iterator[Place | Skipped]:
        runs: list[_Run] = []
        yield from self.walk(node, runs, fixed)
        yield from self._markers(runs)

    def _markers(self, runs: Sequence[_Run]) -> Iterator[Place | Skipped]:
        joined = "".join(run.text for run in runs)
        starts = list(
            itertools.accumulate((len(run.text) for run in runs), initial=0)
        )
        texts = [run.element for run in runs]
        rest: list[str] = []
        end = 0
        for match in _MARKER.finditer(joined):
            name = _valid_name(match[1])
            if not _key(name):
                continue
            rest.append(joined[end : match.start()])
            end = match.end()
            index = bisect.bisect_right(starts, match.start()) - 1
            last = bisect.bisect_left(starts, match.end())
            if any(run.fixed for run in runs[index:last]):
                yield Skipped(api_models.NoticeCode.LOCKED_CONTENT, name)
                continue
            yield Place(
                key=f"name:{_key(name)}",
                kind=Kind.TEXT,
                label=_label(name),
                element=texts[index],
                texts=texts,
                span=match.span(),
                position=runs[index].position,
            )
        rest.append(joined[end:])
        # A separator keeps braces on both sides of a marker apart.
        left = "\x00".join(rest)
        found = [
            index for mark in ("{{", "}}") if (index := left.find(mark)) >= 0
        ]
        if found:
            start = max(0, min(found) - 20)
            yield Skipped(
                api_models.NoticeCode.MALFORMED_MARKER,
                left[start : start + _QUOTE_LENGTH].replace("\x00", " "),
            )

    def walk(
        self,
        node: etree._Element,
        runs: list[_Run],
        fixed: _Fixed = _Fixed.NOTHING,
    ) -> Iterator[Place | Skipped]:
        """Walks below a node, recording the text of its paragraph.

        Yields:
            The places and skipped items below the node.
        """
        two_forms: bool | None = None
        for child in node:
            tag = child.tag
            # Word saves some content, such as text boxes, in two forms. Only
            # the first is read, so that it counts once.
            if tag == _FALLBACK and two_forms is None:
                two_forms = node.find(_CHOICE) is not None
            if tag in _IGNORED or (tag == _FALLBACK and two_forms):
                continue
            self._position += 1
            if tag == _P:
                yield from self._paragraph(child, fixed)
            elif tag == _SDT:
                yield from self._control(child, runs, fixed)
            elif tag == _T or tag in _BREAKS or tag in _CHARACTERS:
                text = _BREAKS.get(str(tag)) or _CHARACTERS.get(str(tag))
                text = text or child.text or ""
                # Each run keeps its element alive, so runs that cannot change
                # what is found are left out: empty ones and repeated breaks.
                if text and not (
                    tag in _BREAKS and runs and runs[-1].element.tag in _BREAKS
                ):
                    runs.append(
                        _Run(
                            self._position,
                            child,
                            text,
                            fixed is not _Fixed.NOTHING,
                        )
                    )
            else:
                yield from self.walk(child, runs, fixed)

    def _control(
        self, node: etree._Element, runs: list[_Run], fixed: _Fixed
    ) -> Iterator[Place | Skipped]:
        properties = node.find(f"{markup.WORD}sdtPr")
        content = node.find(f"{markup.WORD}sdtContent")
        if content is None or _deleted(content):
            return
        values: dict[str, str] = {}
        if properties is not None:
            values = {str(child.tag): _value(child) for child in properties}
        if f"{markup.WORD}group" in values:
            yield from self.walk(content, runs, max(fixed, _Fixed.TEXT))
            return
        locked = (
            fixed is _Fixed.EVERYTHING
            or values.get(f"{markup.WORD}lock", "") in _LOCKS
        )
        if any(tag in values for tag in _CONTAINERS):
            inner = _Fixed.EVERYTHING if locked else fixed
            yield from self.walk(content, runs, inner)
            return
        name, title = _names(values)
        label = title or _label(name)
        rich = properties is None or not any(
            child.tag in _CONTROL_TYPES or child.tag in _UNSUPPORTED
            for child in properties
        )
        if (locked or rich) and _holds_fields(content):
            inner = _Fixed.EVERYTHING if locked else fixed
            yield from self.walk(content, runs, inner)
            return
        # A control separates the text on each side of it.
        runs.append(_Run(self._position, node, "\n", fixed=False))
        place = None
        if locked:
            yield Skipped(api_models.NoticeCode.LOCKED_CONTENT, label)
        elif any(tag in values for tag in _UNSUPPORTED) or (
            rich and not _plain(content)
        ):
            yield Skipped(api_models.NoticeCode.UNSUPPORTED_CONTROL, label)
        elif properties is not None:
            place = _control_place(node, properties, content)
        if place is None:
            return
        if (
            place.kind is Kind.CHOICE
            and not place.options
            and not place.allows_other
        ):
            yield Skipped(api_models.NoticeCode.UNSUPPORTED_CONTROL, label)
            return
        if not place.key:
            self._unnamed += 1
            place = dataclasses.replace(
                place,
                key=f"control:{self._unnamed}",
                label=f"{place.kind.value.title()} {self._unnamed}",
            )
        yield dataclasses.replace(place, position=self._position)


def locate(parts: Sequence[etree._Element]) -> Iterator[Place | Skipped]:
    """Yields every place a value goes.

    Args:
        parts: The roots of the parts that can hold fields.

    Yields:
        Each place. A paragraph's markers follow anything nested in it, so
        order places by their positions.
    """
    walker = _Walker()
    for part in parts:
        yield from walker.walk(part, [])


_LEFT_OUT = {
    api_models.NoticeCode.LOCKED_CONTENT: "locked content",
    api_models.NoticeCode.UNSUPPORTED_CONTROL: "controls that cannot be filled",
    api_models.NoticeCode.MALFORMED_MARKER: "badly formed {{name}} text",
}


def _no_fields_message(codes: Collection[api_models.NoticeCode]) -> str:
    message = (
        "No fields to fill were found. In Word, type {{name}} where a value "
        "goes, or insert a content control, then upload the document again."
    )
    left_out = [text for code, text in _LEFT_OUT.items() if code in codes]
    if left_out:
        listed = ", ".join(left_out)
        message += f" These were left out: {listed}."
    return message


class _Field:
    """Merges the places that share one key, in whatever order they come."""

    def __init__(self, place: Place) -> None:
        self.first = place
        self.titled = place if place.titled else None
        self.count = 1
        self.allows_other = place.allows_other

    def add(self, place: Place) -> None:
        """Counts another place.

        Raises:
            errors.RefusedError: The place cannot take the same value.
        """
        if place.kind is not self.first.kind or sorted(place.options) != sorted(
            self.first.options
        ):
            raise errors.RefusedError(
                api_models.ErrorCode.FIELD_CONFLICT,
                f"The name {_quote(self.first.label)} is used for different "
                "kinds of field or different lists. Give each its own name, "
                "then upload the document again.",
            )
        self.count += 1
        # A value can be typed freely only where every place allows it.
        self.allows_other = self.allows_other and place.allows_other
        if place.titled and (
            self.titled is None or place.position < self.titled.position
        ):
            self.titled = place
        if place.position < self.first.position:
            self.first = place

    def build(self) -> api_models.TemplateField:
        """Describes the field as the API does.

        Returns:
            The published field.
        """
        first = self.first
        common = {
            "id": first.key,
            "label": (self.titled or first).label,
            "occurrences": self.count,
            "type": first.kind.value,
        }
        extra: dict[str, object] = {}
        if first.kind is Kind.DATE:
            extra = {"date_format": first.date_format}
        elif first.kind is Kind.CHOICE:
            extra = {
                "allows_other": self.allows_other,
                "options": [
                    {"label": label, "value": value}
                    for label, value in first.options
                ],
            }
        return api_models.TemplateField.model_validate(common | extra)


def _notice(skipped: Skipped) -> api_models.Notice:
    return api_models.Notice(
        code=skipped.code,
        message=_NOTICES[skipped.code].format(_quote(skipped.text)),
    )


def scan(parts: Sequence[etree._Element]) -> Scan:
    """Lists the fields of a document.

    Args:
        parts: The roots of the parts that can hold fields.

    Returns:
        The fields, in the order they first appear, and the notices.

    Raises:
        errors.RefusedError: The fields conflict, are too many or are missing.
    """
    found_fields: dict[str, _Field] = {}
    notices: dict[Skipped, None] = {}
    skipped_codes: set[api_models.NoticeCode] = set()
    for found in locate(parts):
        if isinstance(found, Skipped):
            skipped_codes.add(found.code)
            if len(notices) < MAX_NOTICES:
                notices[found] = None
        elif found.key in found_fields:
            found_fields[found.key].add(found)
        elif len(found_fields) == MAX_FIELDS:
            raise errors.RefusedError(
                api_models.ErrorCode.CONTENTS_TOO_LARGE,
                f"The document has more than {MAX_FIELDS} fields. Split it "
                "into smaller documents, then upload them.",
            )
        else:
            found_fields[found.key] = _Field(found)
    if not found_fields:
        raise errors.RefusedError(
            api_models.ErrorCode.NO_FIELDS, _no_fields_message(skipped_codes)
        )
    ordered = sorted(found_fields.values(), key=lambda f: f.first.position)
    return Scan(
        [field.build() for field in ordered],
        [_notice(skipped) for skipped in notices],
    )
