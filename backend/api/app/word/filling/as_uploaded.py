"""Turns an upload into the copy that gallery previews show."""

from collections.abc import Mapping

from lxml import etree

from app.word import markup
from app.word.filling import saved_results

_SETTINGS = (f"{markup.WORD}sdtPr", f"{markup.WORD}sdtEndPr")


def _unwrap(control: etree._Element) -> bool:
    """Puts what a control holds in its place, and drops its settings.

    A control that holds anything but its settings and one content element
    stays, and the picture check refuses it.

    Returns:
        True if it was unwrapped.
    """
    held = [node for node in control if node.tag not in _SETTINGS]
    if [node.tag for node in held] != [f"{markup.WORD}sdtContent"]:
        return False
    for child in list(held[0]):
        control.addprevious(child)
    markup.parent_of(control).remove(control)
    return True


def freeze(roots: Mapping[str, etree._Element]) -> set[str]:
    """Leaves Writer no control settings, and no field that it could redo.

    Args:
        roots: The root of each part by its name.

    Returns:
        The names of the parts that changed.
    """
    changed: set[str] = set()
    for name, root in roots.items():
        for control in list(root.iter(f"{markup.WORD}sdt")):
            if _unwrap(control):
                changed.add(name)
        if saved_results.keep(root):
            changed.add(name)
    return changed
