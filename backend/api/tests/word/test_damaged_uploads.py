"""Checks and fills damaged documents, and uploads each filled copy again.

The gallery's copy of each accepted file is one of those filled copies.

`DAMAGE_FILES` sets how many files are tried and `DAMAGE_FIRST` the number of
the first. A number always builds the same file, so a failure repeats.
"""

import collections
import os
import random

import damage
import damage_samples
from lxml import etree
import pytest

from app import api_models
from app.word import check
from app.word import fill
from app.word import markup
from app.word import opening
from app.word import results
from app.word.fields import notices
from app.word.filling import boxes as preview_boxes
from app.word.filling import order as orders
from app.word.filling import prepare
from app.word.places import controls
from app.word.places import names
from app.word.places import place_finder
from app.word.places import places
from app.word.values import run_text

_FIRST = int(os.environ.get("DAMAGE_FIRST", "0"))
_FILES = int(os.environ.get("DAMAGE_FILES", "5000"))
_TEXTS = ("", "x", "two\nlines", "\tindented", "<w:br/> & ]]>")
# The gallery's order without the symbol step, which changes characters.
_GALLERY = orders.Order(values={}, kinds={}, dates=[], as_uploaded=True)


def _answer(
    chooser: random.Random, field: api_models.TemplateField
) -> str | bool:
    match field.root:
        case api_models.CheckboxField():
            return chooser.random() < 0.5
        case api_models.DateField():
            return chooser.choice(("", "2000-02-29"))
        case api_models.ChoiceField(options=options):
            return chooser.choice(("", *(option.label for option in options)))
        case api_models.TextField():
            return chooser.choice(_TEXTS)


def _has_a_field_in_a_control(content: bytes) -> bool:
    return any(
        isinstance(found, places.Place)
        and not found.slices
        and not found.second_form
        for found in place_finder.find(opening.open_package(content))
    )


def _boxes_with_markers(content: bytes) -> set[str]:
    """Finds the controls around {{name}} text that are no field yet.

    Such a control is a text field once nothing is left in it, so it can have
    the name of a field of another kind.

    Returns:
        The ids that they can have as fields.
    """
    boxes = set()
    for part in opening.open_package(content):
        for node in part.iter(f"{markup.WORD}sdt"):
            box = controls.read(node)
            if box is None or not box.is_rich:
                continue
            # A box that can already be a field must clash at the first upload.
            if box.box_with_markers() is not None:
                continue
            texts = box.content.iter(f"{markup.WORD}t")
            if "{{" in "".join(text.text or "" for text in texts):
                boxes.add(f"name:{names.key(box.name)}")
    return boxes


def _may_clash(
    content: bytes, scan: results.Accepted, refused: results.Refused
) -> bool:
    """Checks whether filling can have made the clash that was refused.

    Returns:
        True if a control around {{name}} text can have become the other field,
        or if braces were left over: filling the marker between them can join
        them into a name, as in {{ti{{who}}ck}}.
    """
    boxes = _boxes_with_markers(content)
    has_leftovers = any(
        notice.code == api_models.NoticeCode.MALFORMED_MARKER
        for notice in scan.notices
    )
    return any(
        (has_leftovers or field.root.id in boxes)
        and field.root.type != "text"
        and refused.message == notices.conflict(field.root.label)
        for field in scan.fields
    )


def _is_box(run: etree._Element) -> bool:
    shade = run.find(f"{markup.WORD}rPr/{markup.WORD}shd")
    return shade is not None and shade.get(f"{markup.WORD}fill") == "DCE9F8"


def _drop_unshown_spaces(
    boxed: list[places.Place],
) -> dict[etree._Element, int]:
    """Takes the spaces that Word does not show out of the text with names.

    Returns:
        How many characters went from the start of each text element.
    """
    hidden: dict[etree._Element, int] = {}
    for place in boxed:
        for piece in place.slices:
            if piece.element not in hidden:
                text, before = run_text.shown(piece.element)
                run_text.retype(piece.element, text)
                hidden[piece.element] = before
    return hidden


def _clear_boxed_places(roots: list[etree._Element]) -> None:
    """Takes out of an upload the text that boxes replace."""
    boxed = [
        found
        for found in place_finder.find(roots)
        if isinstance(found, places.Place) and preview_boxes.replaces(found)
    ]
    hidden = _drop_unshown_spaces(boxed)
    for place in reversed(boxed):
        if not place.slices:
            held = markup.child_of(place.element, f"{markup.WORD}sdtContent")
            for node in held.iter(f"{markup.WORD}t"):
                node.text = ""
        for piece in reversed(place.slices):
            text = piece.element.text or ""
            before = hidden[piece.element]
            start = max(piece.start - before, 0)
            end = max(piece.end - before, 0)
            piece.element.text = text[:start] + text[end:]


def _letters(roots: list[etree._Element]) -> list[str]:
    """Reads the text outside the settings of controls and outside boxes.

    Returns:
        The text of each part, without the marks that follow boxes.
    """
    settings = (f"{markup.WORD}sdtPr", f"{markup.WORD}sdtEndPr")
    return [
        "".join(
            node.text or ""
            for node in root.iter(f"{markup.WORD}t")
            if next(node.iterancestors(*settings), None) is None
            and not _is_box(markup.parent_of(node))
        ).replace("\u200e", "")
        for root in roots
    ]


def _check_gallery_copy(content: bytes) -> None:
    """Checks that the copy exists, can be uploaded and keeps the other text."""
    made = fill.make(fill.request(content, _GALLERY))
    assert made.startswith(b"PK"), made
    again = check.examine(made)
    if isinstance(again, results.Refused):
        assert again.code in (
            api_models.ErrorCode.NO_FIELDS,
            api_models.ErrorCode.FIELD_CONFLICT,
        ), again
    uploaded = list(opening.open_package(content))
    _clear_boxed_places(uploaded)
    assert _letters(list(opening.open_package(made))) == _letters(uploaded)


def _try(content: bytes, chooser: random.Random) -> str:
    """Uploads a file, fills it and uploads the filled copy.

    Returns:
        The code of the refusal, or "filled".
    """
    scan = check.examine(content)
    if isinstance(scan, results.Refused):
        return scan.code
    _check_gallery_copy(content)
    answers = {field.root.id: _answer(chooser, field) for field in scan.fields}
    order = prepare.make(scan, answers)
    made = fill.make(fill.request(content, order))
    if not made.startswith(b"PK"):
        return results.Refused.model_validate_json(made).code
    again = check.examine(made)
    if isinstance(again, results.Refused):
        if again.code == api_models.ErrorCode.FIELD_CONFLICT:
            assert _may_clash(content, scan, again), again
            return "filled"
        assert again.code == api_models.ErrorCode.NO_FIELDS, again
        # Only markers are written over, so no field may have been a control.
        assert not _has_a_field_in_a_control(content), again
    return "filled"


@pytest.mark.parametrize("sample", damage_samples.SAMPLES)
def test_an_undamaged_sample_is_filled(sample: bytes) -> None:
    """Checks that the damage starts from files that can be used."""
    assert _try(sample, random.Random(0)) == "filled"


def test_every_damaged_file_is_accepted_or_refused() -> None:
    """Checks that no file crashes the app or gives a copy it refuses."""
    outcomes: collections.Counter[str] = collections.Counter()
    for number in range(_FIRST, _FIRST + _FILES):
        try:
            outcome = _try(damage.build(number), random.Random(number))
        except Exception as error:
            error.add_note(
                f"Repeat with DAMAGE_FIRST={number} DAMAGE_FILES=1 "
                "uv run pytest api/tests/word/test_damaged_uploads.py"
            )
            raise
        outcomes[outcome] += 1
    # The damage must reach both answers to mean anything.
    assert _FILES < 100 or (outcomes["filled"] and len(outcomes) > 1), outcomes
