"""Builds what a filled content control holds, and ends its prompt."""

import copy

from lxml import etree

from app.word import markup
from app.word.fields import prompts

_P = f"{markup.WORD}p"
_T = f"{markup.WORD}t"
_R = f"{markup.WORD}r"
_RUN_PROPERTIES = f"{markup.WORD}rPr"
_BINDINGS = (f"{markup.WORD}dataBinding", f"{markup.WORD_2012}dataBinding")
_STYLE = f"{markup.WORD}rStyle"
_PROMPT_STYLE = "PlaceholderText"
# What keeps text from being seen. A style can hide it too, which stays.
_HIDING = tuple(
    f"{markup.WORD}{name}" for name in ("vanish", "webHidden", "specVanish")
)
_OFF = ("0", "false", "off")


def reveal(properties: etree._Element) -> None:
    """Takes hiding out of run properties, so that an answer is seen.

    A mark that is switched off stays, as it shows what a style hides.

    Args:
        properties: The run properties.
    """
    for child in list(properties):
        if child.tag in _HIDING and child.get(f"{markup.WORD}val") not in _OFF:
            properties.remove(child)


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


def _look(
    properties: etree._Element, content: etree._Element
) -> etree._Element | None:
    """Chooses which run properties new content takes over.

    Returns:
        A copy of the run properties to use, or None for no formatting. A
        control that shows its prompt uses its own settings, and otherwise the
        replaced text keeps its look.
    """
    own = properties.find(_RUN_PROPERTIES)
    first = next(content.iter(_R), None)
    replaced = None if first is None else first.find(_RUN_PROPERTIES)
    if not prompts.is_shown(properties):
        found = own if first is None else replaced
        return None if found is None else copy.deepcopy(found)
    if own is not None:
        return _without(own, prompt_look=False)
    return None if replaced is None else _without(replaced, prompt_look=True)


def formatting(
    properties: etree._Element, content: etree._Element
) -> etree._Element | None:
    """Chooses how the new content of a control looks.

    Args:
        properties: The control's properties.
        content: What the control holds.

    Returns:
        The run properties to use, which hide nothing, or None for no
        formatting.
    """
    look = _look(properties, content)
    if look is not None:
        reveal(look)
    return look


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
    if len(texts) != 1 or texts[0].tag != _T:
        return None
    # A comment inside would leave what follows it in place.
    return None if len(texts[0]) else texts[0]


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


def unbind(properties: etree._Element) -> bool:
    """Ends the tie of a control to stored data.

    Word would otherwise show the stored value instead of the control's text.

    Args:
        properties: The control's properties.

    Returns:
        True if it had one.
    """
    ties = [node for tag in _BINDINGS for node in properties.findall(tag)]
    for node in ties:
        properties.remove(node)
    return bool(ties)


def release(properties: etree._Element) -> None:
    """Ends the prompt of a control and its tie to stored data.

    Word would otherwise treat the answer as a prompt, or show an older stored
    value instead of it.
    """
    for node in properties.findall(prompts.SHOWING):
        properties.remove(node)
    unbind(properties)
