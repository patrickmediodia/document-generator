"""Ticks or unticks a checkbox control."""

from lxml import etree

from app.word import markup
from app.word.fields import prompts
from app.word.filling import content
from app.word.filling import emptying
from app.word.values import checkbox_symbols
from app.word.values import run_text

_VALUE = f"{markup.WORD_2010}val"
_TEXT = f"{markup.WORD}t"
_SYMBOL = f"{markup.WORD}sym"
_FONTS = f"{markup.WORD}rFonts"


def _symbol(box: etree._Element, *, ticked: bool) -> checkbox_symbols.Symbol:
    """Reads the symbol that the box names for a state.

    Returns:
        The symbol to show.
    """
    name = "checkedState" if ticked else "uncheckedState"
    state = box.find(f"{markup.WORD_2010}{name}")
    if state is None:
        return checkbox_symbols.choose(ticked=ticked, code=None, font=None)
    return checkbox_symbols.choose(
        ticked=ticked,
        code=state.get(_VALUE),
        font=state.get(f"{markup.WORD_2010}font"),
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
    run = markup.parent_of(node)
    fonts = run.find(f"{markup.WORD}rPr/{_FONTS}")
    return (
        node.text == wanted.text
        and fonts is not None
        and fonts.get(f"{markup.WORD}ascii") == symbol.font
    )


def _name_font(properties: etree._Element, font: str) -> None:
    """Names a font for every kind of character, in its place in the order."""
    fonts = properties.find(_FONTS)
    if fonts is None:
        # Made within the document, it takes far less memory than made apart.
        fonts = etree.SubElement(properties, _FONTS)
        styled = len(properties) and properties[0].tag == f"{markup.WORD}rStyle"
        properties.insert(1 if styled else 0, fonts)
    fonts.attrib.clear()
    for name in ("ascii", "eastAsia", "hAnsi", "cs"):
        fonts.set(f"{markup.WORD}{name}", font)
    fonts.set(f"{markup.WORD}hint", "eastAsia")


def _retype(text: etree._Element, symbol: checkbox_symbols.Symbol) -> None:
    """Changes the character and font of the only run where they are."""
    run = markup.parent_of(text)
    properties = run.find(f"{markup.WORD}rPr")
    if properties is None:
        properties = etree.SubElement(run, f"{markup.WORD}rPr")
        run.insert(0, properties)
    content.reveal(properties)
    _name_font(properties, symbol.font)
    run_text.retype(text, chr(symbol.code))


def _show(
    control: etree._Element,
    properties: etree._Element,
    held: etree._Element,
    symbol: checkbox_symbols.Symbol,
) -> None:
    """Makes a control's content the symbol, unless it already is."""
    prompted = prompts.is_shown(properties)
    if not prompted and _shows(held, symbol):
        return
    text = content.only_text(held)
    if text is not None and not prompted and not symbol.in_symbol_font:
        _retype(text, symbol)
        return
    look = content.formatting(properties, held)
    if look is None:
        look = etree.Element(f"{markup.WORD}rPr")
    _name_font(look, symbol.font)
    emptying.replace_content(control, content.run(look, [symbol.element()]))


def _state(box: etree._Element, *, ticked: bool) -> None:
    checked = box.find(f"{markup.WORD_2010}checked")
    if checked is None:
        checked = etree.SubElement(box, f"{markup.WORD_2010}checked")
        box.insert(0, checked)
    checked.set(_VALUE, "1" if ticked else "0")


def write(control: etree._Element, *, ticked: bool) -> None:
    """Shows the answer in a checkbox.

    Args:
        control: The checkbox control.
        ticked: The answer.
    """
    properties = markup.child_of(control, f"{markup.WORD}sdtPr")
    held = markup.child_of(control, f"{markup.WORD}sdtContent")
    box = markup.child_of(properties, f"{markup.WORD_2010}checkbox")
    _show(control, properties, held, _symbol(box, ticked=ticked))
    content.release(properties)
    _state(box, ticked=ticked)
