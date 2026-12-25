"""Replaces what a content control shows."""

import copy

from lxml import etree

from app.word import markup

_W15 = "{http://schemas.microsoft.com/office/word/2012/wordml}"
_P = f"{markup.WORD}p"
_T = f"{markup.WORD}t"
_SPACE = "{http://www.w3.org/XML/1998/namespace}space"
_R = f"{markup.WORD}r"
_RUN_PROPERTIES = f"{markup.WORD}rPr"
_SHOWING = f"{markup.WORD}showingPlcHdr"
_STYLE = f"{markup.WORD}rStyle"
_PROMPT_STYLE = "PlaceholderText"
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


def _without(
    properties: etree._Element, *, prompt_look: bool
) -> etree._Element:
    """Copies run properties without the look of a prompt.

    Args:
        properties: The run properties.
        prompt_look: Whether they are the prompt's own, so that its color goes
            as well as its style.

    Returns:
        The copy.
    """
    kept = copy.deepcopy(properties)
    for child in list(kept):
        prompt_style = child.tag == _STYLE and (
            prompt_look or child.get(f"{markup.WORD}val") == _PROMPT_STYLE
        )
        if prompt_style or (prompt_look and child.tag == f"{markup.WORD}color"):
            kept.remove(child)
    return kept


def formatting(
    properties: etree._Element, content: etree._Element
) -> etree._Element | None:
    """Chooses how the new content of a control looks.

    Args:
        properties: The control's properties.
        content: What the control holds.

    Returns:
        A copy of the run properties to use, or None for no formatting. A
        control that shows its prompt uses its own settings, and otherwise the
        replaced text keeps its look.
    """
    own = properties.find(_RUN_PROPERTIES)
    first = next(content.iter(_R), None)
    replaced = None if first is None else first.find(_RUN_PROPERTIES)
    if properties.find(_SHOWING) is None:
        found = own if first is None else replaced
        return None if found is None else copy.deepcopy(found)
    if own is not None:
        return _without(own, prompt_look=False)
    return None if replaced is None else _without(replaced, prompt_look=True)


def only_text(held: etree._Element) -> etree._Element | None:
    """Finds the text of a control that holds one run of text and no more.

    Such text can change where it is, which takes far less time and memory
    than a new run. Word writes most controls this way.

    Args:
        held: What the control holds.

    Returns:
        The text element, or None if the control holds anything else.
    """
    node = held
    if len(node) == 1 and node[0].tag == _P:
        node = node[0]
    runs = [child for child in node if child.tag != f"{markup.WORD}pPr"]
    if len(runs) != 1 or runs[0].tag != _R:
        return None
    texts = [child for child in runs[0] if child.tag != _RUN_PROPERTIES]
    return texts[0] if len(texts) == 1 and texts[0].tag == _T else None


def retype(element: etree._Element, text: str) -> None:
    """Changes what a text element says, to text without breaks or tabs."""
    element.text = text
    if text != text.strip():
        element.set(_SPACE, "preserve")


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
        parent = markup.parent_of(other)
        if parent is first.getparent() and other not in closing:
            parent.remove(other)
        else:
            _clear(other)
    _clear(first)
    return first


def replace(control: etree._Element, new: etree._Element) -> None:
    """Puts one run where a control's content was.

    Args:
        control: The control.
        new: The run that it holds instead.
    """
    content = markup.child_of(control, f"{markup.WORD}sdtContent")
    _empty(control, content).append(new)


def run(
    properties: etree._Element | None, held: list[etree._Element]
) -> etree._Element:
    """Builds a run.

    Returns:
        The run, with its properties first.
    """
    built = etree.Element(_R)
    if properties is not None:
        built.append(properties)
    built.extend(held)
    return built


def release(properties: etree._Element) -> None:
    """Ends the prompt of a control and its tie to stored data.

    Word would otherwise treat the answer as a prompt, or show an older stored
    value instead of it.
    """
    for tag in (
        _SHOWING,
        f"{markup.WORD}dataBinding",
        f"{_W15}dataBinding",
    ):
        for node in properties.findall(tag):
            properties.remove(node)
