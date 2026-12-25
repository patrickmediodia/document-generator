"""Puts one run where a content control's content was."""

from lxml import etree

from app.word import markup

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
# They mark where a bookmark or comment starts and ends, and stay.
_RANGES = frozenset(
    f"{markup.WORD}{name}"
    for name in (
        *("pPr", "bookmarkStart", "bookmarkEnd"),
        *("commentRangeStart", "commentRangeEnd", "permStart", "permEnd"),
    )
)
# Besides the ranges, what can stand between a table and a paragraph without
# being a paragraph to Word.
_NOT_AFTER_A_TABLE = _RANGES | frozenset(
    f"{markup.WORD}{name}"
    for name in (
        *("proofErr", "moveFromRangeStart", "moveFromRangeEnd"),
        *("moveToRangeStart", "moveToRangeEnd"),
    )
)


def _clear(node: etree._Element) -> None:
    for child in list(node):
        if child.tag not in _RANGES:
            node.remove(child)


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
    paragraphs = list(content.iter(_P))
    if not paragraphs:
        _clear(content)
        return _make_room(control, content)
    first, *others = paragraphs
    closing = _after_tables(content)
    for other in others:
        parent = other.getparent()
        # Clearing a paragraph can take out one that stood right inside it.
        if parent is None:
            continue
        if parent is first.getparent() and other not in closing:
            parent.remove(other)
        else:
            _clear(other)
    _clear(first)
    return first


def replace_content(control: etree._Element, new: etree._Element) -> None:
    """Puts one run where a control's content was.

    Args:
        control: The control.
        new: The run that it holds instead.
    """
    content = markup.child_of(control, f"{markup.WORD}sdtContent")
    _empty(control, content).append(new)
