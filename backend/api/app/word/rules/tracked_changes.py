"""Reads the tracked changes that an element is, or records about itself."""

from typing import NamedTuple

from lxml import etree

from app.word import markup

CHANGES = frozenset(
    markup.WORD + name for name in ("ins", "del", "moveFrom", "moveTo")
)
_REMOVING = frozenset(
    markup.WORD + name for name in ("del", "moveFrom", "cellDel")
)


class Change(NamedTuple):
    """A tracked change. Neighbours that compare equal are shown as one."""

    tag: str
    author: object
    date: str | None

    @property
    def removes(self) -> bool:
        """Whether accepting it takes its content out."""
        return self.tag in _REMOVING


def _change(node: etree._Element) -> Change:
    # Without an author nothing says that two changes are one.
    author = node.get(f"{markup.WORD}author") or node
    return Change(str(node.tag), author, node.get(f"{markup.WORD}date"))


# Where a paragraph, table row or cell records its own change.
_MARKS = {
    f"{markup.WORD}p": f"{markup.WORD}pPr/{markup.WORD}rPr",
    f"{markup.WORD}tr": f"{markup.WORD}trPr",
    f"{markup.WORD}tc": f"{markup.WORD}tcPr",
}
_MARK_TAGS = CHANGES | {f"{markup.WORD}cellIns", f"{markup.WORD}cellDel"}


def recorded(node: etree._Element) -> tuple[Change, ...]:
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


def around_content(node: etree._Element) -> tuple[Change, ...]:
    """Reads the changes that an element puts around what it holds.

    A paragraph records a change of its end, not of what it holds.

    Returns:
        The changes, or nothing.
    """
    if node.tag in CHANGES:
        return (_change(node),)
    if node.tag == f"{markup.WORD}p":
        return ()
    return recorded(node)


def is_deleted_row(node: etree._Element) -> bool:
    """Checks for a table row that a tracked change removed.

    Returns:
        True if it is one.
    """
    return (
        node.tag == f"{markup.WORD}tr"
        and node.find(f"{markup.WORD}trPr/{markup.WORD}del") is not None
    )
