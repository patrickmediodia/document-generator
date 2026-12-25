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
# What holds paragraphs, so that a control in it must hold them too.
_BLOCK_PARENTS = frozenset(
    f"{markup.WORD}{name}"
    for name in (
        *("body", "tc", "hdr", "ftr", "txbxContent", "footnote"),
        "endnote",
    )
)
# They mark where a bookmark or comment starts and ends, and stay.
_RANGES = frozenset(
    f"{markup.WORD}{name}"
    for name in (
        *("pPr", "bookmarkStart", "bookmarkEnd"),
        *("commentRangeStart", "commentRangeEnd", "permStart", "permEnd"),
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


def _empty(control: etree._Element, content: etree._Element) -> etree._Element:
    """Empties a control, keeping its first paragraph.

    Args:
        control: The control.
        content: What it holds.

    Returns:
        Where the new run goes.
    """
    paragraphs = list(content.iter(_P))
    if not paragraphs:
        _clear(content)
        parent = control.getparent()
        if parent is not None and parent.tag in _BLOCK_PARENTS:
            return etree.SubElement(content, _P)
        return content
    first, *others = paragraphs
    for other in others:
        parent = markup.parent_of(other)
        if parent is first.getparent():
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
