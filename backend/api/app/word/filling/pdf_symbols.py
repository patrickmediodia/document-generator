"""Prepares the symbols in the copy that becomes a PDF.

LibreOffice loses or overlaps letters in a run that needs several fonts.
"""

import collections
from collections.abc import Iterator, Mapping
import copy
import itertools
import re

from lxml import etree

from app.word import markup
from app.word.values import checkbox_symbols
from app.word.values import run_text

_R = f"{markup.WORD}r"
_T = f"{markup.WORD}t"
_PROPERTIES = f"{markup.WORD}rPr"
_PARAGRAPH = f"{markup.WORD}p"
_SYMBOL_ELEMENT = f"{markup.WORD}sym"
_FONTS = f"{_PROPERTIES}/{markup.WORD}rFonts"
_HINT = f"{markup.WORD}hint"
_ASCII = f"{markup.WORD}ascii"
# LibreOffice draws these beside a word in another script with that word's font.
_LOOKALIKES = {
    "wingdings": dict(
        zip(
            "\uf028\uf029\uf02a\uf06f\uf071\uf072\uf0a8\uf0df"
            "\uf0e0\uf0fb\uf0fc\uf0fd\uf0fe",
            "🕿✆🖂☐❑❒☐←→🗶✓🗷🗹",
            strict=True,
        )
    ),
    "wingdings 2": dict(
        zip(
            "\uf04f\uf050\uf051\uf052\uf053\uf054\uf0a3",
            "🗴✓🗵☑☒☒☐",
            strict=True,
        )
    ),
}
# LibreOffice joins equal neighbors. These invisible marks, in turn, prevent it.
_MARKS = (("w", "100"), ("em", "none"))
# Symbols without braille, and what several fonts of India share: । ॥ ₹
_SIGN = "[\u0964\u0965\u20b9\u2100-\u27ff\u2900-\u2bff\U0001f000-\U0001faff]"
_VARIATIONS = "[\ufe0e\ufe0f\u20e3\U0001f3fb-\U0001f3ff\U000e0020-\U000e007f]*"
_SYMBOL = re.compile(
    "[0-9#*]\ufe0f?\u20e3"
    "|[\U0001f1e6-\U0001f1ff]{2}"
    f"|({_SIGN})\\1*{_VARIATIONS}(?:\u200d{_SIGN}{_VARIATIONS})*"
)
# Symbols beyond a limit stay in their run. This one protects the memory.
_MOST_ADDED_CHARACTERS = 8_000_000
_BARE_RUN = 100
# LibreOffice reads the whole paragraph again for each run.
_MOST_IN_PARAGRAPH = 500
# Each run takes LibreOffice about 2 ms, and a PDF has 20 seconds.
_MOST_IN_DOCUMENT = 3_000


def _pieces(text: str) -> Iterator[tuple[str, bool]]:
    end = 0
    for found in _SYMBOL.finditer(text):
        if found.start() > end:
            yield text[end : found.start()], False
        yield found.group(), True
        end = found.end()
    if end < len(text):
        yield text[end:], False


def _size(properties: etree._Element | None) -> int:
    if properties is None:
        return _BARE_RUN
    return _BARE_RUN + sum(
        len(text or "")
        for node in properties.iter()
        for text in (
            str(node.tag),
            node.text,
            node.tail,
            *itertools.chain(*node.items()),
        )
    )


class _Separator:
    """Splits runs, within the limits of one document."""

    def __init__(self) -> None:
        self._left = _MOST_ADDED_CHARACTERS
        self._symbols_left = _MOST_IN_DOCUMENT
        self._marks = itertools.cycle(_MARKS)
        self._in_paragraph: collections.Counter[etree._Element | None] = (
            collections.Counter()
        )

    def _add_run(
        self,
        before: etree._Element,
        properties: etree._Element | None,
        *,
        symbol: bool,
    ) -> etree._Element:
        run = etree.Element(_R)
        before.addnext(run)
        if properties is not None:
            run.append(copy.deepcopy(properties))
        if symbol:
            own = run.find(_PROPERTIES)
            if own is None:
                own = etree.SubElement(run, _PROPERTIES)
            name, value = next(self._marks)
            if own.find(f"{markup.WORD}{name}") is None:
                mark = etree.SubElement(own, f"{markup.WORD}{name}")
                mark.set(f"{markup.WORD}val", value)
        return run

    def split(self, run: etree._Element) -> bool:
        """Splits a run at its symbols.

        Returns:
            True if it was split.
        """
        properties = run.find(_PROPERTIES)
        held = [node for node in run if node is not properties]
        pieces = [
            list(_pieces(run_text.shown(node)[0])) if node.tag == _T else []
            for node in held
        ]
        symbols = sum(symbol for piece in pieces for _, symbol in piece)
        cost = (2 * symbols + 1) * _size(properties)
        paragraph = next(run.iterancestors(_PARAGRAPH), None)
        in_paragraph = self._in_paragraph[paragraph] + symbols
        if (
            not symbols
            or cost > self._left
            or symbols > self._symbols_left
            or in_paragraph > _MOST_IN_PARAGRAPH
        ):
            return False
        self._left -= cost
        self._symbols_left -= symbols
        self._in_paragraph[paragraph] = in_paragraph
        last, plain = run, None
        for node, cut in zip(held, pieces, strict=True):
            for text, symbol in cut or [("", False)]:
                if symbol or plain is None:
                    last = self._add_run(last, properties, symbol=symbol)
                    plain = None if symbol else last
                last.append(run_text.text_element(text) if text else node)
        markup.parent_of(run).remove(run)
        return True


def _replace(root: etree._Element) -> bool:
    replaced = False
    for node in list(root.iter(_SYMBOL_ELEMENT, _T)):
        run = markup.parent_of(node)
        fonts = run.find(_FONTS)
        run_font = "" if fonts is None else fonts.get(_ASCII, "").casefold()
        if node.tag == _T:
            font, text = run_font, node.text or ""
        else:
            font = node.get(f"{markup.WORD}font", "").casefold()
            code = checkbox_symbols.number(node.get(f"{markup.WORD}char", ""))
            text = chr(0xF000 | (code or 0))
        known = _LOOKALIKES.get(font, {})
        if not text or not all(character in known for character in text):
            continue
        shown = "".join(known[character] for character in text)
        run.replace(node, run_text.text_element(shown))
        # Anything else in the run may need the font.
        if fonts is not None and run_font in _LOOKALIKES and len(run) == 2:
            markup.parent_of(fonts).remove(fonts)
        replaced = True
    return replaced


def _unmark(root: etree._Element) -> bool:
    # LibreOffice draws a marked symbol with another font.
    marked = [
        fonts
        for symbol in root.iter(_SYMBOL_ELEMENT)
        for fonts in markup.parent_of(symbol).findall(_FONTS)
        if _HINT in fonts.attrib
    ]
    for fonts in marked:
        fonts.attrib.pop(_HINT, None)
    return bool(marked)


def prepare(roots: Mapping[str, etree._Element]) -> set[str]:
    """Changes the symbols of a filled document.

    Args:
        roots: The root of each part by its name.

    Returns:
        The names of the parts that changed.
    """
    separator = _Separator()
    changed: set[str] = set()
    for name, root in roots.items():
        replaced = _replace(root)
        if _unmark(root) or replaced:
            changed.add(name)
        runs = [
            markup.parent_of(text)
            for text in root.iter(_T)
            if text.text and _SYMBOL.search(text.text)
        ]
        for run in dict.fromkeys(runs):
            if run.tag == _R and separator.split(run):
                changed.add(name)
    return changed
