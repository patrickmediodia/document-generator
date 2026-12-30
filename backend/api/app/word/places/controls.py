"""Reads one content control: its kind and what can fill it."""

import dataclasses
import functools
import re
import unicodedata

from lxml import etree

from app import shared_models
from app.word import markup
from app.word.places import names
from app.word.places import places
from app.word.places import prompts
from app.word.values import checkbox_symbols

REMOVED = (f"{markup.WORD}del", f"{markup.WORD}moveFrom")


def _value(node: etree._Element, name: str = "val") -> str:
    return node.get(f"{markup.WORD}{name}", "")


def _holds_controls(content: etree._Element) -> bool:
    return any(
        not _is_google_wrapper(_values(node))
        for node in content.iter(f"{markup.WORD}sdt")
    )


def _symbol_count(content: etree._Element) -> int:
    """Counts the characters that some content shows, leaving out spaces.

    Marks and formatting characters, such as a variation selector or a
    zero-width space, show nothing of their own.

    Returns:
        The number, without what was removed.
    """
    count = 0
    walker = etree.iterwalk(
        content, events=("start",), tag=(*REMOVED, *_CHARACTERS)
    )
    for _, node in walker:
        if node.tag in REMOVED:
            walker.skip_subtree()
        elif node.tag == f"{markup.WORD}sym":
            count += 1
        else:
            count += sum(
                unicodedata.category(character) not in _UNSEEN
                for character in "".join((node.text or "").split())
            )
    return count


def _is_removed(content: etree._Element) -> bool:
    """Checks whether tracked changes removed all that some content holds.

    What is removed is a run or a paragraph. An answer put in a removed
    paragraph would not be seen.

    Content with controls of its own is judged control by control.

    Returns:
        True if nothing is left.
    """
    if _holds_controls(content):
        return False
    removed = False
    walker = etree.iterwalk(
        content, events=("start",), tag=(*REMOVED, f"{markup.WORD}r")
    )
    for _, node in walker:
        if node.tag not in REMOVED:
            return False
        # Skipping what it holds counts each removed run once.
        walker.skip_subtree()
        held = node.iter(f"{markup.WORD}r", f"{markup.WORD}p")
        removed = removed or next(held, None) is not None
    return removed


def _values(node: etree._Element) -> dict[str, str]:
    """Reads the value of each property of a control, by its tag.

    Returns:
        The values, or none if it has no properties element.
    """
    properties = node.find(f"{markup.WORD}sdtPr")
    if properties is None:
        return {}
    return {str(child.tag): _value(child) for child in properties}


def _is_google_wrapper(values: dict[str, str]) -> bool:
    """Checks for a control that Google Docs puts around exported content.

    Args:
        values: The control's properties.

    Returns:
        True if it has Google's tag, and no title or kind that a person or
        Google gave it.
    """
    tag = values.get(f"{markup.WORD}tag", "")
    kinds = (*_KINDS, *_UNSUPPORTED, *_WRAPPERS, f"{markup.WORD}group")
    return (
        _GOOGLE_TAG.fullmatch(tag) is not None
        and not values.get(f"{markup.WORD}alias")
        and not any(kind in values for kind in kinds)
    )


def _holds_part_of_a_field(content: etree._Element) -> bool:
    """Checks whether a field reaches from inside some content to outside.

    Returns:
        True if it does, so that replacing the content would break the field.
    """
    opened = 0
    for node in content.iter(f"{markup.WORD}fldChar"):
        kind = node.get(f"{markup.WORD}fldCharType")
        if kind == "begin":
            opened += 1
        elif not opened:
            # An end or a separator of a field that began outside.
            return True
        elif kind == "end":
            opened -= 1
    return opened > 0


def _is_ticked(checkbox: etree._Element) -> bool:
    """Reads the state of a checkbox control.

    The symbol that the control shows does not count.

    Returns:
        True if the box is ticked. A missing or unknown state is unticked, and
        a state without a value is ticked, as that is the value's default.
    """
    state = checkbox.find(f"{markup.WORD_2010}checked")
    if state is None:
        return False
    value = checkbox_symbols.setting(state, "val")
    return value is None or value in ("1", "true", "on")


def _date_format(kind: etree._Element) -> str | None:
    written = kind.find(f"{markup.WORD}dateFormat")
    return None if written is None else _value(written) or None


def _is_words_prompt(items: list[etree._Element]) -> bool:
    """Checks whether a list starts with the entry that Word adds to ask.

    Word words it in its own language, so it is known by its form: it has no
    display text, where every other item has one.

    Returns:
        True if it does.
    """
    shown = [f"{markup.WORD}displayText" in item.attrib for item in items]
    return len(shown) > 1 and not shown[0] and all(shown[1:])


def _options(
    kind: etree._Element, prompt: str | None
) -> tuple[tuple[str, str], ...]:
    """Reads the items of a list, leaving out empty ones and the prompt.

    Returns:
        The label and value of each item.
    """
    items = list(kind.iter(f"{markup.WORD}listItem"))
    if _is_words_prompt(items):
        items = items[1:]
    options: list[tuple[str, str]] = []
    for item in items:
        value = _value(item, "value")
        label = _value(item, "displayText") or value
        if value and label != prompt:
            options.append((label, value))
    return tuple(options)


_KINDS = {
    f"{markup.WORD}text": places.Kind.TEXT,
    f"{markup.WORD}date": places.Kind.DATE,
    f"{markup.WORD}dropDownList": places.Kind.CHOICE,
    f"{markup.WORD}comboBox": places.Kind.CHOICE,
    f"{markup.WORD_2010}checkbox": places.Kind.CHECKBOX,
}
_UNSUPPORTED = (f"{markup.WORD}picture", f"{markup.WORD_2012}repeatingSection")
# Controls that only wrap other content.
_WRAPPERS = (
    f"{markup.WORD}docPartObj",
    f"{markup.WORD}docPartList",
    f"{markup.WORD}citation",
    f"{markup.WORD}bibliography",
    f"{markup.WORD}equation",
    f"{markup.WORD_2012}repeatingSectionItem",
)
_GOOGLE_TAG = re.compile(r"goog_rdk_[0-9]+")
# What shows one character or more.
_CHARACTERS = (f"{markup.WORD}t", f"{markup.WORD}sym", f"{markup.MATH}t")
# Unicode's nonspacing marks and formatting characters.
_UNSEEN = ("Mn", "Cf")
# References to notes, which are lost with the run that holds them.
_NOTES = (f"{markup.WORD}footnoteReference", f"{markup.WORD}endnoteReference")
# Content that a plain text value cannot replace.
_OBJECTS = (
    f"{markup.WORD}tbl",
    f"{markup.WORD}drawing",
    f"{markup.WORD}pict",
    f"{markup.WORD}object",
)


@dataclasses.dataclass(frozen=True)
class Control:
    """One content control with a content element, which can be empty."""

    element: etree._Element
    content: etree._Element
    properties: etree._Element | None
    # The value of each property, by its tag.
    values: dict[str, str]

    @functools.cached_property
    def title(self) -> str:
        """The title that Word shows on it."""
        return names.read(self.values.get(f"{markup.WORD}alias", ""))

    @functools.cached_property
    def name(self) -> str:
        """What it matches by: its tag, or else its title."""
        tag = names.read(self.values.get(f"{markup.WORD}tag", ""))
        # A tag of only underscores has nothing to match by.
        return tag if names.key(tag) else self.title

    @property
    def is_group(self) -> bool:
        """Whether it fixes its text, but not the controls in it."""
        return f"{markup.WORD}group" in self.values

    @property
    def is_wrapper(self) -> bool:
        """Whether it only wraps other content."""
        return self.is_google_wrapper or any(
            tag in self.values for tag in _WRAPPERS
        )

    @functools.cached_property
    def is_google_wrapper(self) -> bool:
        """Whether Google Docs wrapped what it holds when exporting it."""
        return _is_google_wrapper(self.values)

    @property
    def is_locked(self) -> bool:
        """Whether the author locked what it holds."""
        # Google Docs writes this lock itself, around content nobody locked.
        if self.is_google_wrapper:
            return False
        lock = self.values.get(f"{markup.WORD}lock", "")
        return lock in ("contentLocked", "sdtContentLocked")

    @property
    def is_rich(self) -> bool:
        """Whether it can hold any content, as it names no kind."""
        return not any(
            tag in _KINDS or tag in _UNSUPPORTED for tag in self.values
        )

    @property
    def label(self) -> str:
        """What people see it called."""
        return self.title or names.label(self.name)

    def holds_fields(self) -> bool:
        """Checks whether it has controls or markers in it.

        Google's wrappers do not count, but what is in them does.

        Returns:
            True if it does.
        """
        text: list[str] = []
        for node in self.content.iter(f"{markup.WORD}sdt", f"{markup.WORD}t"):
            if node.tag != f"{markup.WORD}sdt":
                text.append(node.text or "")
            elif not _is_google_wrapper(_values(node)):
                return True
        joined = "".join(text)
        return "{{" in joined or "}}" in joined

    def box_with_markers(self) -> places.BoxWithMarkers | None:
        """Describes the field it can become once its markers are gone.

        Returns:
            The box, or None if it stays no field: it has a kind of its own,
            only wraps, holds other controls or more than a value can replace.
        """
        holds_controls = _holds_controls(self.content)
        if not self.is_rich or self.is_wrapper or holds_controls:
            return None
        found = self.place()
        if not isinstance(found, places.Place):
            return None
        return places.BoxWithMarkers(found.key)

    def _words(self) -> str:
        """Reads the text in it, with its paragraphs apart.

        Returns:
            The text, without what was removed.
        """
        words: list[str] = []
        walker = etree.iterwalk(
            self.content,
            events=("start",),
            tag=(*REMOVED, f"{markup.WORD}p", f"{markup.WORD}t"),
        )
        for _, node in walker:
            if node.tag in REMOVED:
                walker.skip_subtree()
            elif node.tag == f"{markup.WORD}p":
                words.append(" ")
            else:
                words.append(node.text or "")
        return " ".join("".join(words).split())

    def place(
        self,
    ) -> places.Place | places.Skipped | places.WithoutSettings | None:
        """Describes what a value fills.

        Returns:
            The place, with an empty key if the control has nothing to match
            by. If it cannot be filled, why. Its words if it has no
            properties element, or None if it has neither.
        """
        if self.properties is None and (words := self._words()):
            return places.WithoutSettings(words)
        if not self._is_fillable():
            return self._unsupported()
        if self.properties is None:
            return None
        place = self._describe(self.properties)
        nothing_to_choose = not place.options and not place.allows_other
        if place.kind is places.Kind.CHOICE and nothing_to_choose:
            return self._unsupported()
        if place.kind is places.Kind.CHECKBOX and self._holds_more():
            return self._unsupported(holds_words=True)
        return place

    def _is_fillable(self) -> bool:
        if any(tag in self.values for tag in _UNSUPPORTED):
            return False
        if _holds_part_of_a_field(self.content):
            return False
        return not self.is_rich or self._is_plain()

    def _is_plain(self) -> bool:
        """Checks whether it holds at most one paragraph of text.

        Returns:
            True if it does.
        """
        paragraphs = self.content.iter(f"{markup.WORD}p")
        next(paragraphs, None)
        return (
            next(paragraphs, None) is None
            and next(self.content.iter(*_OBJECTS), None) is None
        )

    def _holds_more(self) -> bool:
        """Checks whether it holds more than the symbol of a check box.

        Returns:
            True if it does.
        """
        others = self.content.iter(*_OBJECTS, *_NOTES)
        return next(others, None) is not None or _symbol_count(self.content) > 1

    def _unsupported(self, *, holds_words: bool = False) -> places.Skipped:
        code = shared_models.NoticeCode.UNSUPPORTED_CONTROL
        return places.Skipped(code, self.label, holds_words)

    def _describe(self, properties: etree._Element) -> places.Place:
        node = next(
            (child for child in properties if child.tag in _KINDS), None
        )
        kind = places.Kind.TEXT if node is None else _KINDS[str(node.tag)]
        date_format = None
        options: tuple[tuple[str, str], ...] = ()
        checked = False
        if node is not None and kind is places.Kind.DATE:
            date_format = _date_format(node)
        elif node is not None and kind is places.Kind.CHOICE:
            options = _options(node, self._prompt())
        elif node is not None and kind is places.Kind.CHECKBOX:
            checked = _is_ticked(node)
        key = names.key(self.name)
        return places.Place(
            key=f"name:{key}" if key else "",
            kind=kind,
            label=self.label,
            element=self.element,
            titled=bool(self.title),
            date_format=date_format,
            options=options,
            checked=checked,
            allows_other=(
                node is not None and node.tag == f"{markup.WORD}comboBox"
            ),
        )

    def _prompt(self) -> str | None:
        """Reads the text that asks for a value, if the control shows it.

        Returns:
            The text, or None.
        """
        if not prompts.is_shown(self.properties):
            return None
        texts = self.content.iter(f"{markup.WORD}t")
        return "".join(text.text or "" for text in texts)


def read(node: etree._Element) -> Control | None:
    """Reads a control.

    Returns:
        The control, or None if it has no content element or tracked changes
        removed all of its content.
    """
    content = node.find(f"{markup.WORD}sdtContent")
    if content is None:
        return None
    properties = node.find(f"{markup.WORD}sdtPr")
    control = Control(node, content, properties, _values(node))
    # A Google wrapper is never a field, so it needs no check for removed
    # content, which would scan nested wrappers again at each level.
    if not control.is_google_wrapper and _is_removed(content):
        return None
    return control
