"""Puts one run where a content control's content was."""

from lxml import etree

from app.word import markup
from app.word.rules import tracked_changes

_P = f"{markup.WORD}p"
_TABLE = f"{markup.WORD}tbl"
_ROW = f"{markup.WORD}tr"
_CELL = f"{markup.WORD}tc"
# They can be at any level, so what is in them is at the level around them.
_WRAPPERS = frozenset(
    [
        *(
            f"{markup.WORD}{name}"
            for name in ("sdt", "sdtContent", "customXml")
        ),
        *(
            f"{markup.COMPATIBILITY}{name}"
            for name in ("AlternateContent", "Choice", "Fallback")
        ),
    ]
)
# What a control needs around its run, by what it is in. Without an entry it is
# in a line of text, where a run can be as it is.
_AROUND_A_RUN = {
    **{
        f"{markup.WORD}{name}": (_P,)
        for name in (
            *("body", "tc", "hdr", "ftr", "txbxContent", "footnote"),
            "endnote",
        )
    },
    _ROW: (_CELL, _P),
    _TABLE: (_ROW, _CELL, _P),
}
# They mark where a bookmark, comment or other range starts and ends, and stay.
_RANGES = frozenset(
    f"{markup.WORD}{name}"
    for name in (
        *("bookmarkStart", "bookmarkEnd", "permStart", "permEnd"),
        *("commentRangeStart", "commentRangeEnd"),
        *("moveFromRangeStart", "moveFromRangeEnd"),
        *("moveToRangeStart", "moveToRangeEnd"),
        *(
            f"customXml{change}Range{end}"
            for change in ("Ins", "Del", "MoveFrom", "MoveTo")
            for end in ("Start", "End")
        ),
    )
)
# What can stand around paragraphs, and stays with what is left of them.
_AROUND_PARAGRAPHS = _WRAPPERS | frozenset(
    [_TABLE, _ROW, _CELL]
    + [
        f"{markup.WORD}{name}"
        for name in ("ins", "moveTo", "del", "moveFrom", "smartTag")
    ]
)
_PROPERTIES = frozenset(
    f"{markup.WORD}{name}"
    for name in (
        *("pPr", "sdtPr", "sdtEndPr", "customXmlPr", "smartTagPr"),
        *("tblPr", "tblGrid", "tblPrEx", "trPr", "tcPr"),
    )
)
# Besides the ranges, what can stand between a table and a paragraph without
# being a paragraph to Word.
_NOT_AFTER_A_TABLE = _RANGES | frozenset([f"{markup.WORD}proofErr"])
# A range inside a text box starts and ends there, and goes with it.
_TEXT_BOX = f"{markup.WORD}txbxContent"


def _holding_ranges(content: etree._Element) -> set[etree._Element]:
    """Finds what holds an end of a range.

    It is looked for once, so that removing the many elements that hold none
    takes no time. Most controls have no range at all.

    Args:
        content: The content of a control.

    Returns:
        Every element below the content that has such an end inside it.
    """
    holding: set[etree._Element] = set()
    for mark in content.iter(*_RANGES):
        above: list[etree._Element] = []
        node = markup.parent_of(mark)
        while node is not content and node not in holding:
            if node.tag == _TEXT_BOX:
                above.clear()
            else:
                above.append(node)
            node = markup.parent_of(node)
        holding.update(above)
    return holding


def _lift(
    node: etree._Element,
    holding: set[etree._Element],
    removed: etree._Element,
) -> None:
    """Moves the ends of ranges below a node to before a removed one."""
    for child in list(node):
        if child.tag in _RANGES:
            removed.addprevious(child)
        elif child in holding:
            _lift(child, holding, removed)


def _remove(node: etree._Element, holding: set[etree._Element]) -> None:
    """Removes a node, but leaves the ends of ranges where it was.

    A range can start inside and end outside, so both its ends have to stay.
    One inside a text box starts and ends there, and goes with it.

    Args:
        node: The node.
        holding: The elements that have an end of a range inside them.
    """
    if node in holding:
        _lift(node, holding, node)
    markup.parent_of(node).remove(node)


def _clear(node: etree._Element, holding: set[etree._Element]) -> None:
    for child in list(node):
        if child.tag not in _RANGES and child.tag != f"{markup.WORD}pPr":
            _remove(child, holding)


def _sweep(
    node: etree._Element,
    holding: set[etree._Element],
    paragraphs: list[etree._Element],
) -> None:
    """Removes what stands beside the paragraphs, and lists those.

    A row that a tracked change removed is no longer shown, and stays.

    Args:
        node: The content of a control, or what stands around paragraphs.
        holding: The elements that have an end of a range inside them.
        paragraphs: The paragraphs so far.
    """
    for child in list(node):
        if child.tag == _P:
            paragraphs.append(child)
        elif tracked_changes.is_deleted_row(child):
            continue
        elif child.tag in _AROUND_PARAGRAPHS:
            _sweep(child, holding, paragraphs)
        elif child.tag not in _RANGES and child.tag not in _PROPERTIES:
            _remove(child, holding)


def _make_room(
    control: etree._Element, content: etree._Element
) -> etree._Element:
    """Builds what an empty control needs around a run at its level.

    Args:
        control: The control.
        content: What it holds, which has no paragraph.

    Returns:
        Where the run goes.
    """
    around = markup.parent_of(control)
    while around.tag in _WRAPPERS:
        around = markup.parent_of(around)
    node = content
    for tag in _AROUND_A_RUN.get(str(around.tag), ()):
        node = etree.SubElement(node, tag)
    return node


def _after_tables(content: etree._Element) -> set[etree._Element | None]:
    """Finds what comes next after each table, past any markers.

    Looking from each table, rather than back from each paragraph, takes time
    in line with the size of the content.

    Returns:
        Those nodes, with None for a table that nothing follows.
    """
    return {
        next(
            (
                node
                for node in table.itersiblings()
                if node.tag not in _NOT_AFTER_A_TABLE
            ),
            None,
        )
        for table in content.iter(_TABLE)
    }


def _empty(control: etree._Element, content: etree._Element) -> etree._Element:
    """Empties a control, keeping its first paragraph.

    A paragraph after a table stays too, as a cell cannot end with a table.

    Args:
        control: The control.
        content: What it holds.

    Returns:
        Where the new run goes.
    """
    holding = _holding_ranges(content)
    paragraphs: list[etree._Element] = []
    if next(content.iter(_P), None) is not None:
        _sweep(content, holding, paragraphs)
    if not paragraphs:
        _clear(content, holding)
        return _make_room(control, content)
    first, *others = paragraphs
    closing = _after_tables(content)
    beside = first.getparent()
    for other in others:
        if other.getparent() is beside and other not in closing:
            _remove(other, holding)
        else:
            _clear(other, holding)
    _clear(first, holding)
    return first


def replace_content(control: etree._Element, new: etree._Element) -> None:
    """Puts one run where a control's content was.

    Args:
        control: The control.
        new: The run that it holds instead.
    """
    content = markup.child_of(control, f"{markup.WORD}sdtContent")
    _empty(control, content).append(new)
