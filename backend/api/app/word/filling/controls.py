"""Writes a text, date or list answer into a content control."""

import datetime

from lxml import etree

from app.word import markup
from app.word.fields import places
from app.word.fields import prompts
from app.word.filling import content
from app.word.filling import emptying
from app.word.values import run_text

_VALUE = f"{markup.WORD}val"


def _date(properties: etree._Element, day: str) -> None:
    """Stores the date that Word's date picker opens on."""
    node = properties.find(f"{markup.WORD}date")
    if node is None:
        return
    full = f"{markup.WORD}fullDate"
    node.attrib.pop(full, None)
    if day:
        datetime.date.fromisoformat(day)
        node.set(full, f"{day}T00:00:00Z")


def _list(properties: etree._Element, label: str, prompt: str | None) -> None:
    """Stores the value of the chosen item, or none.

    An item that repeats the prompt is no choice. It goes with the prompt, so
    that a filled copy lists what the upload did.
    """
    last = f"{markup.WORD}lastValue"
    for kind in ("dropDownList", "comboBox"):
        node = properties.find(f"{markup.WORD}{kind}")
        if node is None:
            continue
        node.attrib.pop(last, None)
        for item in list(node.iter(f"{markup.WORD}listItem")):
            value = item.get(f"{markup.WORD}value", "")
            shown = item.get(f"{markup.WORD}displayText", "") or value
            if shown == prompt:
                markup.parent_of(item).remove(item)
            elif (
                value and run_text.clean(shown) == label and not node.get(last)
            ):
                # Of items with one label, the first is stored.
                node.set(last, value)


def _lines(properties: etree._Element, text: str) -> None:
    """Lets a plain text control hold the line breaks it receives."""
    node = properties.find(f"{markup.WORD}text")
    if node is not None and "\n" in text:
        node.set(f"{markup.WORD}multiLine", "1")


def write(place: places.Place, value: str, written: str) -> None:
    """Writes an answer into the control of a place.

    Args:
        place: A place filled from a control that is no checkbox.
        value: The answer; a date as YYYY-MM-DD.
        written: What the control shows.
    """
    control = place.element
    properties = markup.child_of(control, f"{markup.WORD}sdtPr")
    held = markup.child_of(control, f"{markup.WORD}sdtContent")
    text = content.only_text(held)
    prompted = prompts.is_shown(properties)
    prompt = (
        "".join(node.text or "" for node in held.iter(f"{markup.WORD}t"))
        if prompted
        else None
    )
    if text is None or prompted or "\n" in written or "\t" in written:
        run_properties = content.formatting(properties, held)
        emptying.replace_content(
            control, content.run(run_properties, run_text.elements(written))
        )
    else:
        run_text.retype(text, run_text.clean(written))
        for look in markup.parent_of(text).findall(f"{markup.WORD}rPr"):
            content.reveal(look)
    content.release(properties)
    if place.kind is places.Kind.DATE:
        _date(properties, value)
    elif place.kind is places.Kind.CHOICE:
        _list(properties, written, prompt)
    else:
        _lines(properties, written)
