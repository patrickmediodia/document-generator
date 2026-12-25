"""Ticks or unticks a checkbox control."""

from lxml import etree

from app.word import checkbox_symbols
from app.word import markup
from app.word.filling import content

_W14 = "{http://schemas.microsoft.com/office/word/2010/wordml}"
_VALUE = f"{_W14}val"
_TEXT = f"{markup.WORD}t"
_SYMBOL = f"{markup.WORD}sym"
_FONTS = f"{markup.WORD}rFonts"


def _symbol(box: etree._Element, ticked: bool) -> checkbox_symbols.Symbol:
    """Reads the symbol that the box names for a state.

    Returns:
        The symbol to show.
    """
    state = box.find(f"{_W14}{'checked' if ticked else 'unchecked'}State")
    if state is None:
        return checkbox_symbols.choose(ticked, None, None)
    return checkbox_symbols.choose(
        ticked, state.get(_VALUE), state.get(f"{_W14}font")
    )


def _shows(held: etree._Element, symbol: checkbox_symbols.Symbol) -> bool:
    """Checks whether a control's content is already the symbol.

    Returns:
        True if it shows nothing but the symbol, in its font.
    """
    shown = [
        node
        for node in held.iter(_TEXT, _SYMBOL)
        if node.tag == _SYMBOL or node.text
    ]
    if len(shown) != 1:
        return False
    wanted = symbol.element()
    node = shown[0]
    if symbol.in_symbol_font:
        return node.tag == wanted.tag and dict(node.attrib) == dict(
            wanted.attrib
        )
    run = node.getparent()
    assert run is not None
    fonts = run.find(f"{markup.WORD}rPr/{_FONTS}")
    return (
        node.text == wanted.text
        and fonts is not None
        and fonts.get(f"{markup.WORD}ascii") == symbol.font
    )


def _in_font(properties: etree._Element | None, font: str) -> etree._Element:
    """Names a font for every kind of character.

    Returns:
        The run properties, with the font in its place in their order.
    """
    if properties is None:
        properties = etree.Element(f"{markup.WORD}rPr")
    for old in properties.findall(_FONTS):
        properties.remove(old)
    names = ("ascii", "eastAsia", "hAnsi", "cs")
    fonts = etree.Element(
        _FONTS, {f"{markup.WORD}{name}": font for name in names}
    )
    fonts.set(f"{markup.WORD}hint", "eastAsia")
    styled = len(properties) and properties[0].tag == f"{markup.WORD}rStyle"
    properties.insert(1 if styled else 0, fonts)
    return properties


def _state(box: etree._Element, ticked: bool) -> None:
    checked = box.find(f"{_W14}checked")
    if checked is None:
        checked = etree.Element(f"{_W14}checked")
        box.insert(0, checked)
    checked.set(_VALUE, "1" if ticked else "0")


def write(control: etree._Element, ticked: bool) -> None:
    """Shows the answer in a checkbox.

    Args:
        control: The checkbox control.
        ticked: The answer.
    """
    properties = control.find(f"{markup.WORD}sdtPr")
    held = control.find(f"{markup.WORD}sdtContent")
    assert properties is not None and held is not None
    box = properties.find(f"{_W14}checkbox")
    assert box is not None
    symbol = _symbol(box, ticked)
    prompted = properties.find(f"{markup.WORD}showingPlcHdr") is not None
    if prompted or not _shows(held, symbol):
        look = _in_font(content.formatting(properties, held), symbol.font)
        content.replace(control, content.run(look, [symbol.element()]))
    content.release(properties)
    _state(box, ticked)
