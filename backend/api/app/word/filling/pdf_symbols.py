"""Changes how a document holds its symbols, so that LibreOffice draws them.

In a run that needs three fonts, such as one each for Hindi, a box and an
emoji, LibreOffice draws letters on top of each other. It also loses letters
when a sign that the fonts of two languages hold follows both. So each symbol
gets a run of its own.

LibreOffice also draws a symbol of Wingdings with another font when the run is
marked as East Asian. Only the copy that becomes a PDF is changed.
"""

import collections
from collections.abc import Iterator, Mapping
import copy
import itertools
import re

from lxml import etree

from app.word import markup
from app.word.values import run_text

_R = f"{markup.WORD}r"
_T = f"{markup.WORD}t"
_PROPERTIES = f"{markup.WORD}rPr"
_PARAGRAPH = f"{markup.WORD}p"
_SYMBOL_ELEMENT = f"{markup.WORD}sym"
_FONTS = f"{_PROPERTIES}/{markup.WORD}rFonts"
_HINT = f"{markup.WORD}hint"
# LibreOffice joins neighbors that look the same. These two, in turn, keep them
# apart and change nothing that is seen: letters of the usual width, and no
# emphasis mark. Another font or language would make LibreOffice look for the
# fonts of the whole paragraph again, which takes long.
_MARKS = (("w", "100"), ("em", "none"))
# Arrows, boxes, stars and the like, without braille, which is writing. Also
# what the fonts of several languages of India share: the rupee and full stops.
_SIGN = "[\u0964\u0965\u20b9\u2100-\u27ff\u2900-\u2bff\U0001f000-\U0001faff]"
# What changes the look of the sign before it, such as its color.
_CHANGES = "[\ufe0e\ufe0f\u20e3\U0001f3fb-\U0001f3ff\U000e0020-\U000e007f]*"
_SYMBOL = re.compile(
    # A digit on a key, a flag, or a sign that can repeat or join others.
    "[0-9#*]\ufe0f?\u20e3"
    "|[\U0001f1e6-\U0001f1ff]{2}"
    f"|({_SIGN})\\1*{_CHANGES}(?:\u200d{_SIGN}{_CHANGES})*"
)
# What the new runs of one document take, in characters. An ordinary one has
# about 300 with its properties. Further symbols stay where they are.
_MOST_ADDED = 8_000_000
_BARE_RUN = 100
# The symbols of one paragraph that get a run. LibreOffice reads the whole
# paragraph for each.
_MOST_IN_PARAGRAPH = 500


def _pieces(text: str) -> Iterator[tuple[str, bool]]:
    """Cuts text before and after each symbol.

    Yields:
        Each piece, and whether it is a symbol.
    """
    end = 0
    for found in _SYMBOL.finditer(text):
        if found.start() > end:
            yield text[end : found.start()], False
        yield found.group(), True
        end = found.end()
    if end < len(text):
        yield text[end:], False


def _size(properties: etree._Element | None) -> int:
    """Estimates what one run with these properties takes, without its text.

    Returns:
        About the length of its XML, in characters.
    """
    if properties is None:
        return _BARE_RUN
    return _BARE_RUN + sum(
        len(str(node.tag)) + sum(map(len, itertools.chain(*node.items())))
        for node in properties.iter()
    )


class _Separator:
    """Rebuilds runs, until it has added as much as it may."""

    def __init__(self) -> None:
        self._left = _MOST_ADDED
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
        """Adds a run that looks like the one it is made from.

        Returns:
            The run, without content.
        """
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
        """Splits a run at its symbols, if there is room for the copies.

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
            or in_paragraph > _MOST_IN_PARAGRAPH
        ):
            return False
        self._left -= cost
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


def _unmark(root: etree._Element) -> bool:
    """Takes the East Asian mark from the symbols that name their own font.

    Returns:
        True if there was one.
    """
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
        if _unmark(root):
            changed.add(name)
        runs = [
            markup.parent_of(text)
            for text in root.iter(_T)
            if text.text and _SYMBOL.search(text.text)
        ]
        # A run comes up once for each of its texts.
        for run in dict.fromkeys(runs):
            if run.tag == _R and separator.split(run):
                changed.add(name)
    return changed
