"""Tells whether a control shows the text that asks for a value."""

from lxml import etree

from app.word import markup

SHOWING = f"{markup.WORD}showingPlcHdr"
_OFF = ("0", "false", "off")


def is_shown(properties: etree._Element | None) -> bool:
    """Reads the mark that Word puts on a control that shows its prompt.

    Args:
        properties: The control's properties.

    Returns:
        True if the mark is there and not switched off.
    """
    mark = None if properties is None else properties.find(SHOWING)
    return mark is not None and mark.get(f"{markup.WORD}val") not in _OFF
