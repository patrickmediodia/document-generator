"""Reads the tracked changes that an element is, or records about itself."""

from typing import NamedTuple

from lxml import etree

from app.word import markup

_CHANGES = tuple(
    markup.WORD + name for name in ("ins", "del", "moveFrom", "moveTo")
)
_REMOVING = frozenset(
    markup.WORD + name for name in ("del", "moveFrom", "cellDel")
)
# Where a paragraph, table row or cell records its own change.
_MARKS = {
    f"{markup.WORD}p": f"{markup.WORD}pPr/{markup.WORD}rPr",
    f"{markup.WORD}tr": f"{markup.WORD}trPr",
    f"{markup.WORD}tc": f"{markup.WORD}tcPr",
}
_MARK_TAGS = frozenset(
    [*_CHANGES, f"{markup.WORD}cellIns", f"{markup.WORD}cellDel"]
)


class _Change(NamedTuple):
    """A tracked change. Neighbours that compare equal are shown as one."""

    tag: str
    author: object
    date: str | None


def _change(node: etree._Element) -> _Change:
    # Without an author nothing says that two changes are one.
    author = node.get(f"{markup.WORD}author") or node
    return _Change(str(node.tag), author, node.get(f"{markup.WORD}date"))


def _marked(node: etree._Element) -> tuple[_Change, ...]:
    """Reads the change that a paragraph, row or cell records about itself.

    Returns:
        The change, or nothing.
    """
    path = _MARKS.get(str(node.tag))
    # A large document can be mostly empty paragraphs.
    if path is None or len(node) == 0:
        return ()
    return tuple(
        _change(mark)
        for mark in node.iterfind(f"{path}/*")
        if mark.tag in _MARK_TAGS
    )
