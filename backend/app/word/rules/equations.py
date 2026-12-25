"""Judges which math elements are too empty to stand inside one change.

A math element is one change with its neighbors only if it shows a reader
something: a letter or an object in a run, reached through `_HOLDERS`. Word may
keep the changes on the two sides of any other apart, so the app does.
"""

from lxml import etree

from app.word import markup
from app.word.rules import elements
from app.word.rules import tracked_changes

_PARAGRAPH = f"{elements.MATH}oMathPara"
_EQUATION = f"{elements.MATH}oMath"
_RUN = f"{elements.MATH}r"
_SYMBOL = f"{markup.WORD}sym"


# Drawn in a run without a letter.
_OBJECTS = elements.tags(
    markup.WORD, "noBreakHyphen footnoteReference endnoteReference"
)
# Drawn only if they hold something.
_DRAWINGS = elements.tags(markup.WORD, "drawing pict object")
# What, besides math, a reader sees the content of. Alternative content and
# unknown elements are left out, because a reader can see nothing of them.
_HOLDERS = tracked_changes.CHANGES | elements.tags(
    markup.WORD,
    "r sdt sdtContent hyperlink smartTag customXml dir bdo fldSimple",
)


def _is_holder(tag: str) -> bool:
    if tag in _HOLDERS:
        return True
    # A phantom hides what it holds.
    return tag.startswith(elements.MATH) and not tag.endswith(("Pr", "}phant"))


def _is_drawn(node: etree._Element) -> bool:
    """Checks for a letter or an object.

    Returns:
        True if a run that holds it shows something.
    """
    if node.tag == _SYMBOL:
        return node.get(f"{markup.WORD}char") is not None
    if node.tag in _OBJECTS:
        return True
    if node.tag in _DRAWINGS:
        return next(node.iterchildren(etree.Element), None) is not None
    if node.tag not in elements.TEXT:
        return False
    # Comments are no letters, and blanks and format characters show nothing.
    letters = etree.tostring(
        node, method="text", encoding="unicode", with_tail=False
    )
    return any(char.isprintable() and not char.isspace() for char in letters)


def _shows(
    node: etree._Element, stops: tuple[str, ...], *, in_run: bool
) -> bool:
    """Looks for something a reader sees inside an element.

    Args:
        node: The element.
        stops: The equations that are judged by themselves.
        in_run: The element is a run, or only tracked changes part it from one.

    Returns:
        True if there is something.
    """
    for child in node.iterchildren(etree.Element):
        tag = str(child.tag)
        if in_run and _is_drawn(child):
            return True
        if tag in stops or not _is_holder(tag):
            continue
        run = tag in elements.RUNS or (
            in_run and tag in tracked_changes.CHANGES
        )
        if _shows(child, stops, in_run=run):
            return True
    return False


def parts_changes(node: etree._Element) -> bool:
    """Checks for a math element that keeps the changes around it apart.

    Args:
        node: An element that holds more of a field's code.

    Returns:
        True for an equation or a paragraph of them that shows nothing, and for
        a math run outside an equation.
    """
    if node.tag == _RUN:
        return next(node.iterancestors(_EQUATION), None) is None
    if node.tag == _EQUATION:
        return not _shows(node, (_PARAGRAPH, _EQUATION), in_run=False)
    if node.tag == _PARAGRAPH:
        return not _shows(node, (_PARAGRAPH,), in_run=False)
    return False
