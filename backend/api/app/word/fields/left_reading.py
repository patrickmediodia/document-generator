"""Reads a package's parts for what stays, and hands it to the collector."""

from collections.abc import Callable, Iterator, Mapping
import urllib.parse

from lxml import etree

from app.word import markup
from app.word.fields import controls
from app.word.fields import left_instructions
from app.word.fields import left_names
from app.word.fields import markers
from app.word.package import parts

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
# What an element must hold for anything in it to be reported.
_REPORTABLE = (
    _FIELD_MARK,
    _SIMPLE_FIELD,
    "{*}docPr",
    "{*}cNvPr",
    f"{_VML}*",
    *_LINKING,
)
# What is met in a part: besides those, what decides how they are read.
_STORY = (*controls.REMOVED, _CONTROL, _CODE, *_REPORTABLE)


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

    def kind_of(self, key: str) -> left_names.Where | None:
        """Tells what a notice says of one link.

        Returns:
            The kind of place, or None if filling takes the link out.
        """
        if key in self.staying or key not in self.replaced:
            return left_names.Where.LINK
        return left_names.Where.KEPT_LINK if self.replaced[key] else None


class Reading:
    """What was read of one package."""

    def __init__(self) -> None:
        """Starts with nothing read."""
        self.names = left_names.LeftNames()
        # The parts with fields, by name, to read once the controls are known.
        self._stories: dict[str, etree._Element] = {}
        # The names in link targets, once for each relationship: whose link,
        # which relationship and the name's key. A marker itself would keep
        # the whole address.
        self._links: dict[tuple[str, str, str], str] = {}
        # Those past the limit on the links that are kept apart, by key.
        self._other_links: dict[str, str] = {}

    def _add_description(
        self, node: etree._Element, where: left_names.Where
    ) -> None:
        tag = str(node.tag)
        words = _PICTURE_WORDS if tag.startswith(_VML) else _DRAWING_WORDS
        for attribute in words:
            self.names.add_markers(where, node.get(attribute, ""))

    def _read_story(
        self,
        root: etree._Element,
        where: left_names.Where | None,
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
            left_instructions.add(self.names, "".join(pieces), where)
        return references

    def _read_node(
        self,
        node: etree._Element,
        codes: list[list[str]],
        where: left_names.Where | None,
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
            left_instructions.add(self.names, instruction, where)
        elif str(node.tag).rpartition("}")[2] in _LINK_NAMES:
            references.add(node)
        else:
            self._add_description(node, where or left_names.Where.PICTURE)

    def _add_field_mark(
        self,
        mark: etree._Element,
        codes: list[list[str]],
        where: left_names.Where | None,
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
                self.names.add(left_names.Where.FIELD, name)
        elif codes:
            left_instructions.add(self.names, "".join(codes[-1]), where)
            # What follows the separator is the field's result.
            codes[-1].clear()
            if kind == "end":
                codes.pop()

    def _add_comments(self, root: etree._Element) -> None:
        for text in _paragraph_texts(root):
            self.names.add_markers(left_names.Where.COMMENT, text)
        self._read_story(root, left_names.Where.COMMENT, {})

    def _add_link(self, source: str, relationship: str, address: str) -> None:
        for marker in markers.read(address):
            link = (source, relationship, marker.key)
            if link in self._links or len(self._links) < left_names.MAX_COUNTED:
                self._links[link] = marker.name
            elif len(self._other_links) <= left_names.MAX_COUNTED:
                # Named as a link that stays, so that none is passed over.
                self._other_links[marker.key] = marker.name

    def _add_links(self, name: str, root: etree._Element) -> None:
        for node in parts.relationship_elements(root):
            if node.get("Type") == _HYPERLINK:
                address = urllib.parse.unquote(node.get("Target", ""))
                source = parts.source_of(name)
                self._add_link(source, node.get("Id", ""), address)

    def _add_properties(self, root: etree._Element) -> None:
        wanted = _PROPERTIES[str(root.tag)]
        # Each property is read once, however deep its elements are.
        for node in root.iterchildren(*wanted):
            self.names.add_markers(
                left_names.Where.PROPERTY, "".join(node.itertext())
            )

    def read(
        self, name: str, root: etree._Element, *, has_fields: bool
    ) -> None:
        """Reads a part for its links, comments or properties.

        A part with fields is kept, and read once the controls are known.

        Args:
            name: The part's lower-case name.
            root: The part's root element.
            has_fields: Whether it can hold fields.
        """
        if has_fields:
            self._stories[name] = root
        if root.tag == _COMMENTS:
            self._add_comments(root)
        elif root.tag in _PROPERTIES:
            self._add_properties(root)
        else:
            self._add_links(name, root)

    def reportable(self) -> Callable[[etree._Element], bool]:
        """Looks for anything in the parts that a notice could be about.

        Returns:
            A check of whether a control holds such a thing. Most documents
            and controls hold text only.
        """
        # Looked for once, so that other documents cost next to nothing.
        if not any(map(_holds_reportable, self._stories.values())):
            return lambda _: False
        return _holds_reportable

    def groups(
        self, filled: Mapping[etree._Element, bool]
    ) -> list[left_names.Group]:
        """Reads the parts with fields, then puts together all that was found.

        Args:
            filled: The controls that get filled, and whether each can keep
                what it holds.

        Returns:
            Each kind of place that something was found in, in order.
        """
        references = {
            name: self._read_story(root, None, filled)
            for name, root in self._stories.items()
        }
        unused = _References()
        for (source, relationship, key), name in self._links.items():
            where = references.get(source, unused).kind_of(relationship)
            if where is not None:
                self.names.add(where, name, key)
        for key, name in self._other_links.items():
            self.names.add(left_names.Where.LINK, name, key)
        return list(self.names.groups())
