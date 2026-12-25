"""Collects the names and fields that stay as they are, by where they stand."""

from collections.abc import Iterator, Mapping
import enum
import re
from typing import NamedTuple
import urllib.parse

from lxml import etree

from app.word import controls
from app.word import markers
from app.word import markup
from app.word import parts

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


_HYPERLINK = f"{markup.OFFICE_RELATIONSHIPS}/hyperlink"
_RELATIONSHIP_ID = f"{{{markup.OFFICE_RELATIONSHIPS}}}id"
# The elements that use a link's relationship.
_LINK_NAMES = ("hyperlink", "hlinkClick", "hlinkHover")
_LINKING = tuple("{*}" + name for name in _LINK_NAMES)
_CONTROL = f"{markup.WORD}sdt"
_COMMENTS = f"{markup.WORD}comments"
_PACKAGE = "http://schemas.openxmlformats.org/package/2006"
_OFFICE = "http://schemas.openxmlformats.org/officeDocument/2006"
_DC = "{http://purl.org/dc/elements/1.1/}"
# The elements of each properties part that hold what people type. Every
# element of the custom ones does.
_PROPERTIES = {
    f"{{{_PACKAGE}/metadata/core-properties}}coreProperties": (
        f"{_DC}title",
        f"{_DC}subject",
    ),
    f"{{{_OFFICE}/extended-properties}}Properties": (
        f"{{{_OFFICE}/extended-properties}}Company",
    ),
    f"{{{_OFFICE}/custom-properties}}Properties": ("*",),
}
_PARAGRAPH = f"{markup.WORD}p"
_TEXTS = (*markers.TEXT_ELEMENTS, f"{markup.MATH}t")
_FIELD_MARK = f"{markup.WORD}fldChar"
_SIMPLE_FIELD = f"{markup.WORD}fldSimple"
_CODE = f"{markup.WORD}instrText"
_VML = "{urn:schemas-microsoft-com:vml}"
# The attributes that describe a drawing and an older picture.
_DRAWING_WORDS = ("descr", "title")
_PICTURE_WORDS = ("alt", "title", f"{markup.OFFICE_VML}title")
_STORY = (
    *controls.REMOVED,
    _CONTROL,
    *_LINKING,
    _FIELD_MARK,
    _SIMPLE_FIELD,
    _CODE,
    "{*}docPr",
    "{*}cNvPr",
    f"{_VML}*",
)
# A field's code ends at a space, a quote or a switch.
_CODE_NAME = re.compile(r'\s*([^\s"\\]*)')
# What an element must hold for anything in it to be reported.
_REPORTABLE = (
    _FIELD_MARK,
    _SIMPLE_FIELD,
    "{*}docPr",
    "{*}cNvPr",
    f"{_VML}*",
    *_LINKING,
)
_MERGE_NAME = re.compile(r'\s*(?:"([^"]*)"|([^\s"\\]+))?')
# Fields of a mail merge letter that stand for several of its columns.
_MERGE_BLOCKS = {
    "ADDRESSBLOCK": "AddressBlock",
    "GREETINGLINE": "GreetingLine",
}
# The words of an instruction: quoted, a switch, bare, or what parts them.
_WORDS = re.compile(r'"(?:\\.|[^"\\])*"?|\\.?|[^\s"\\]+|\s+', re.DOTALL)


def _paragraph_texts(root: etree._Element) -> Iterator[str]:
    """Joins the text of each paragraph, without what was removed.

    Yields:
        The text of each paragraph. One inside another is by itself.
    """
    open_paragraphs: list[list[str]] = []
    walker = etree.iterwalk(
        root,
        events=("start", "end"),
        tag=(*controls.REMOVED, _PARAGRAPH, *_TEXTS),
    )
    for event, node in walker:
        if node.tag == _PARAGRAPH:
            if event == "start":
                open_paragraphs.append([])
            else:
                yield "".join(open_paragraphs.pop())
        elif event == "start" and node.tag in controls.REMOVED:
            walker.skip_subtree()
        elif event == "start" and open_paragraphs:
            open_paragraphs[-1].append(markers.text_of(node))


def _form_field_name(mark: etree._Element) -> str | None:
    """Reads the name of an older form field.

    Returns:
        The name, which can be empty, or None if the mark starts none.
    """
    data = mark.find(f"{markup.WORD}ffData")
    if data is None:
        return None
    name = data.find(f"{markup.WORD}name")
    return "" if name is None else name.get(f"{markup.WORD}val", "")


def _without_tooltip(switches: str) -> str:
    """Leaves out what a link shows when the pointer rests on it.

    Returns:
        The rest of the instruction of a HYPERLINK field.
    """
    kept: list[str] = []
    is_tooltip = False
    for word in _WORDS.findall(switches):
        if word.lower() == "\\o":
            is_tooltip = True
        elif not is_tooltip:
            kept.append(word)
        elif not word.isspace():
            is_tooltip = False
    return "".join(kept)


def _holds_reportable(node: etree._Element) -> bool:
    return next(node.iter(*_REPORTABLE), None) is not None


class _References:
    """The links that one part uses, by their relationship IDs."""

    def __init__(self) -> None:
        """Starts with none."""
        self.staying: set[str] = set()
        # Those in filled controls, and whether such a control can keep them.
        self.replaced: dict[str, bool] = {}

    def add(self, node: etree._Element) -> None:
        """Takes in a link outside every filled control."""
        self.staying.add(node.get(_RELATIONSHIP_ID, ""))

    def add_replaced(self, control: etree._Element, *, can_stay: bool) -> None:
        """Takes in the links of a control that gets filled."""
        for node in control.iter(*_LINKING):
            key = node.get(_RELATIONSHIP_ID, "")
            self.replaced[key] = can_stay or self.replaced.get(key, False)

    def kind_of(self, key: str) -> Where | None:
        """Tells what a notice says of one link.

        Returns:
            The kind of place, or None if filling takes the link out.
        """
        if key in self.staying or key not in self.replaced:
            return Where.LINK
        return Where.KEPT_LINK if self.replaced[key] else None


class LeftNames:
    """The names and fields found so far, without copies."""

    def __init__(self) -> None:
        """Starts with nothing found."""
        # What is quoted of each name, by what tells the names apart.
        self._found: dict[Where, dict[str, str]] = {}
        # The parts with fields, by name, to read once the controls are known.
        self._stories: dict[str, etree._Element] = {}
        # The names in link targets: whose link, which relationship, the name
        # and its key. A marker itself would keep the whole address.
        self._links: list[tuple[str, str, str, str]] = []
        # Whether any part with fields holds something to report.
        self._has_reportable: bool | None = None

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

    def _add_markers(self, where: Where, text: str) -> None:
        for marker in markers.read(text):
            self.add(where, marker.name, marker.key)

    def _add_instruction(self, instruction: str, where: Where | None) -> None:
        """Takes in one field's instruction.

        Args:
            instruction: The whole instruction.
            where: The kind of place, if the part decides it.
        """
        # It matches at the start, as every part of it is optional.
        _, written, rest = _CODE_NAME.split(instruction, maxsplit=1)
        code = written.upper()
        if where is not None:
            self._add_markers(where, urllib.parse.unquote(instruction))
        elif code == "HYPERLINK":
            address = urllib.parse.unquote(_without_tooltip(rest))
            self._add_markers(Where.LINK, address)
        elif code == "MERGEFIELD":
            # It matches at the start, as every part of it is optional.
            _, quoted, bare, switches = _MERGE_NAME.split(rest, maxsplit=1)
            self.add(Where.FIELD, quoted or bare or "")
            self._add_markers(Where.INSTRUCTION, switches)
        elif code in _MERGE_BLOCKS:
            self.add(Where.FIELD, _MERGE_BLOCKS[code])
            self._add_markers(Where.INSTRUCTION, rest)
        else:
            self._add_markers(Where.INSTRUCTION, instruction)

    def _add_description(self, node: etree._Element, where: Where) -> None:
        tag = str(node.tag)
        words = _PICTURE_WORDS if tag.startswith(_VML) else _DRAWING_WORDS
        for attribute in words:
            self._add_markers(where, node.get(attribute, ""))

    def _read_story(
        self,
        root: etree._Element,
        where: Where | None,
        filled: Mapping[etree._Element, bool],
    ) -> _References:
        """Reads the instructions and picture descriptions of one part.

        Args:
            root: The part's root element.
            where: The kind of place, if the part decides it.
            filled: The controls that get filled, which nothing is left of,
                and whether each can keep what it holds.

        Returns:
            The links that the part uses.
        """
        # The pieces of each instruction that is open, the innermost last.
        codes: list[list[str]] = []
        references = _References()
        walker = etree.iterwalk(root, events=("start",), tag=_STORY)
        for _, node in walker:
            if node.tag in controls.REMOVED:
                walker.skip_subtree()
            elif node.tag != _CONTROL:
                self._read_node(node, codes, where, references)
            elif node in filled:
                references.add_replaced(node, can_stay=filled[node])
                walker.skip_subtree()
        for pieces in codes:
            self._add_instruction("".join(pieces), where)
        return references

    def _read_node(
        self,
        node: etree._Element,
        codes: list[list[str]],
        where: Where | None,
        references: _References,
    ) -> None:
        """Reads one element of a part that stays in a filled copy."""
        if node.tag == _CODE:
            if codes:
                codes[-1].append(node.text or "")
        elif node.tag == _FIELD_MARK:
            self._add_field_mark(node, codes, where)
        elif node.tag == _SIMPLE_FIELD:
            instruction = node.get(f"{markup.WORD}instr", "")
            self._add_instruction(instruction, where)
        elif str(node.tag).rpartition("}")[2] in _LINK_NAMES:
            references.add(node)
        else:
            self._add_description(node, where or Where.PICTURE)

    def _add_field_mark(
        self,
        mark: etree._Element,
        codes: list[list[str]],
        where: Where | None,
    ) -> None:
        """Follows where the instructions of complex fields start and end."""
        kind = mark.get(f"{markup.WORD}fldCharType")
        if kind == "begin":
            if codes:
                # No name reaches across a field inside an instruction.
                codes[-1].append("\n")
            codes.append([])
            name = _form_field_name(mark)
            if name is not None and where is None:
                self.add(Where.FIELD, name)
        elif codes:
            self._add_instruction("".join(codes[-1]), where)
            # What follows the separator is the field's result.
            codes[-1].clear()
            if kind == "end":
                codes.pop()

    def _add_comments(self, root: etree._Element) -> None:
        for text in _paragraph_texts(root):
            self._add_markers(Where.COMMENT, text)
        self._read_story(root, Where.COMMENT, {})

    def _add_links(self, name: str, root: etree._Element) -> None:
        for node in parts.relationship_elements(root):
            if node.get("Type") == _HYPERLINK:
                address = urllib.parse.unquote(node.get("Target", ""))
                source = parts.source_of(name)
                self._links.extend(
                    (source, node.get("Id", ""), marker.name, marker.key)
                    for marker in markers.read(address)
                )

    def _add_properties(self, root: etree._Element) -> None:
        wanted = _PROPERTIES[str(root.tag)]
        # Each property is read once, however deep its elements are.
        for node in root.iterchildren(*wanted):
            self._add_markers(Where.PROPERTY, "".join(node.itertext()))

    def read(self, name: str, root: etree._Element) -> None:
        """Reads a part for its links, comments or properties.

        Any other part is passed over.

        Args:
            name: The part's lower-case name.
            root: The part's root element.
        """
        if root.tag == _COMMENTS:
            self._add_comments(root)
        elif root.tag in _PROPERTIES:
            self._add_properties(root)
        else:
            self._add_links(name, root)

    def add_story(self, name: str, root: etree._Element) -> None:
        """Keeps a part with fields, which `read_stories` reads."""
        self._stories[name] = root

    def can_report_in(self, control: etree._Element) -> bool:
        """Checks for anything in a control that a notice could be about.

        Call it once every part with fields was added.

        Returns:
            True if there is. Most documents and controls hold text only.
        """
        if self._has_reportable is None:
            # Looked for once, so that other documents cost next to nothing.
            self._has_reportable = any(
                map(_holds_reportable, self._stories.values())
            )
        return self._has_reportable and _holds_reportable(control)

    def read_stories(self, filled: Mapping[etree._Element, bool]) -> None:
        """Reads the parts with fields, and then decides about the links.

        Args:
            filled: The controls that get filled, and whether each can keep
                what it holds.
        """
        references = {
            name: self._read_story(root, None, filled)
            for name, root in self._stories.items()
        }
        unused = _References()
        for source, relationship, name, key in self._links:
            where = references.get(source, unused).kind_of(relationship)
            if where is not None:
                self.add(where, name, key)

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
