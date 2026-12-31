"""Replaces date, choice and checkbox controls with static gallery blanks."""

from collections.abc import Iterable

from lxml import etree

from app import api_models
from app import errors
from app.word import markup
from app.word.filling import content
from app.word.filling import emptying
from app.word.places import places
from app.word.values import run_text

_WORD = markup.WORD
_KINDS = ("{*}date", "{*}dropDownList", "{*}comboBox", "{*}checkbox")


def _require(*, safe: bool) -> None:
    """Rejects ambiguous gallery blanks.

    Raises:
        errors.RefusedError: A control cannot be blanked safely.
    """
    if not safe:
        raise errors.RefusedError(
            api_models.ErrorCode.PREVIEW_UNAVAILABLE,
            "Could not make a blank preview.",
        )


def needs_blank(place: places.Place, kind: places.Kind | None) -> bool:
    """Returns whether a matching field needs a static replacement."""
    _require(safe=kind is place.kind)
    return place.kind is not places.Kind.TEXT


def _replace(place: places.Place) -> None:
    control = place.element
    properties = control.findall(_WORD + "sdtPr")
    contents = control.findall(_WORD + "sdtContent")
    _require(safe=len(properties) == len(contents) == 1)
    kinds = properties[0].iterchildren(
        *_KINDS, _WORD + "text", _WORD + "richText"
    )
    _require(safe=len(list(kinds)) == 1)
    held = contents[0]
    _require(safe=next(held.iter(_WORD + "sdt"), None) is None)
    mark = "☐" if place.kind is places.Kind.CHECKBOX else ""
    run = content.run(None, [run_text.text_element(mark)])
    emptying.replace_content(control, run)
    _require(safe=list(held.iter(_WORD + "r")) == [run])
    for child in list(held):
        control.addprevious(child)
    markup.parent_of(control).remove(control)


def flatten(
    controls: Iterable[places.Place], stories: Iterable[etree._Element]
) -> None:
    """Blanks recognized controls and refuses any remaining live choices."""
    for place in controls:
        _replace(place)
    for story in stories:
        _require(safe=next(story.iter(*_KINDS, "{*}dataBinding"), None) is None)
