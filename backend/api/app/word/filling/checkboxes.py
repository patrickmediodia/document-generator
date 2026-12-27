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


def _shown(held: etree._Element) -> tuple[etree._Element, int, str] | None:
    """Reads the only character that a control shows.

    Returns:
        The element that holds it, its code and its font, or None if the
        control shows more or less than one character.
    """
    shown = [
        node
        for node in held.iter(_TEXT, _SYMBOL)
        if node.tag == _SYMBOL or node.text
    ]
    if len(shown) != 1:
        return None
    node = shown[0]
    if node.tag == _SYMBOL:
        code = node.get(f"{markup.WORD}char", "")
        number = checkbox_symbols.number(code)
        font = node.get(f"{markup.WORD}font")
    else:
        text = node.text or ""
        number = ord(text) if len(text) == 1 else None
        fonts = markup.parent_of(node).find(f"{markup.WORD}rPr/{_FONTS}")
        font = None if fonts is None else fonts.get(f"{markup.WORD}ascii")
    if number is None or font is None:
        return None
    return node, number, font


def _gives(code: str | None, font: str, shown: int) -> bool:
    """Checks whether a code in a font is the character shown.

    Returns:
        True if it is.
    """
    symbol = checkbox_symbols.choose(ticked=True, code=code, font=font)
    # A code that names no symbol gives the default one in its own font.
    return (symbol.code, symbol.font) == (shown, font)


def _font_shown(
    box: etree._Element, held: etree._Element, code: str | None
) -> str | None:
    """Finds the font of a symbol for which the box names none.

    LibreOffice names no font with a box's symbols. The content's font is that
    of the symbol it shows, and serves the other one only if both codes are of
    a symbol font, or neither is.

    Returns:
        The font, or None if nothing tells it.
    """
    shown = _shown(held)
    if shown is None:
        return None
    _, number, font = shown
    if _gives(code, font, number):
        return font
    symbolic = checkbox_symbols.is_symbol_font_code(code)
    wanted = checkbox_symbols.choose(ticked=True, code=code, font=font)
    if symbolic and not wanted.in_symbol_font:
        return None
    for name in ("checkedState", "uncheckedState"):
        state = box.find(f"{markup.WORD_2010}{name}")
        if state is None:
            continue
        other = checkbox_symbols.setting(state, "val")
        same = checkbox_symbols.is_symbol_font_code(other) == symbolic
        if same and _gives(other, font, number):
            return font
    return None


def _symbol(
    box: etree._Element, held: etree._Element, *, ticked: bool
) -> checkbox_symbols.Symbol:
    """Reads the symbol that the box names for a state.

    Returns:
        The symbol to show.
    """
    name = "checkedState" if ticked else "uncheckedState"
    state = box.find(f"{markup.WORD_2010}{name}")
    if state is None:
        return checkbox_symbols.choose(ticked=ticked, code=None, font=None)
    code = checkbox_symbols.setting(state, "val")
    font = checkbox_symbols.setting(state, "font")
    if font is None:
        font = _font_shown(box, held, code)
        if font is None and checkbox_symbols.is_symbol_font_code(code):
            code = None
    return checkbox_symbols.choose(ticked=ticked, code=code, font=font)


def _shows(held: etree._Element, symbol: checkbox_symbols.Symbol) -> bool:
    """Checks whether a control's content is already the symbol.

    Returns:
        True if it shows nothing but the symbol, in its font.
    """
    shown = _shown(held)
    if shown is None:
        return False
    node, number, font = shown
    wanted = symbol.element()
    return node.tag == wanted.tag and (number, font) == (
        symbol.code,
        symbol.font,
    )


def _name_font(
    properties: etree._Element, symbol: checkbox_symbols.Symbol
) -> None:
    """Names the symbol's font for every kind of character, in its place."""
    fonts = properties.find(_FONTS)
    if fonts is None:
        # Made within the document, it takes far less memory than made apart.
        fonts = etree.SubElement(properties, _FONTS)
        styled = len(properties) and properties[0].tag == f"{markup.WORD}rStyle"
        properties.insert(1 if styled else 0, fonts)
    fonts.attrib.clear()
    for name in ("ascii", "eastAsia", "hAnsi", "cs"):
        fonts.set(f"{markup.WORD}{name}", symbol.font)
    # Word needs the hint to draw a typed box in this font. A symbol element
    # names its own font, and LibreOffice loses it beside the hint.
    if not symbol.in_symbol_font:
        fonts.set(f"{markup.WORD}hint", "eastAsia")


def _retype(text: etree._Element, symbol: checkbox_symbols.Symbol) -> None:
    """Changes the character and font of the only run where they are."""
    run = markup.parent_of(text)
    properties = run.find(f"{markup.WORD}rPr")
    if properties is None:
        properties = etree.SubElement(run, f"{markup.WORD}rPr")
        run.insert(0, properties)
    content.reveal(properties)
    _name_font(properties, symbol)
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
    _name_font(look, symbol)
    emptying.replace_content(control, content.run(look, [symbol.element()]))


def _state(box: etree._Element, *, ticked: bool) -> None:
    checked = box.find(f"{markup.WORD_2010}checked")
    if checked is None:
        checked = etree.SubElement(box, f"{markup.WORD_2010}checked")
        box.insert(0, checked)
    checked.attrib.pop(f"{markup.WORD}val", None)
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
    _show(control, properties, held, _symbol(box, held, ticked=ticked))
    content.release(properties)
    _state(box, ticked=ticked)
