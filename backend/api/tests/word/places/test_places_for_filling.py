"""Tests what finding places says to the code that fills them."""

import collections

import documents
from lxml import etree

from app.word.fields import field_list
from app.word.places import place_finder
from app.word.places import places

UNNAMED = documents.control(documents.TEXT)


def _text_box(inner: str) -> str:
    """Saves a paragraph in the two forms of a text box.

    Returns:
        The XML of a paragraph that holds both.
    """
    box = f"<w:txbxContent><w:p>{inner}</w:p></w:txbxContent>"
    return (
        "<w:p><w:r><mc:AlternateContent>"
        f'<mc:Choice Requires="wps">{box}</mc:Choice>'
        f"<mc:Fallback>{box}</mc:Fallback>"
        "</mc:AlternateContent></w:r></w:p>"
    )


def _part(body: str) -> etree._Element:
    return etree.fromstring(
        documents.part("document", f"<w:body>{body}</w:body>")
    )


def _places(body: str) -> list[places.Place]:
    return [
        found
        for found in place_finder.find([_part(body)])
        if isinstance(found, places.Place)
    ]


def _covered(place: places.Place) -> list[tuple[str, str]]:
    return [
        (
            etree.QName(piece.element).localname,
            (piece.element.text or "-")[piece.start : piece.end],
        )
        for piece in place.slices
    ]


def test_says_which_part_of_which_element_a_marker_covers() -> None:
    """Checks a marker after a tab, a break and a control."""
    body = (
        f"<w:p><w:r><w:tab/><w:br/></w:r>{UNNAMED}<w:r><w:t>a {{{{b</w:t>"
        "<w:noBreakHyphen/><w:t></w:t><w:t>c}} d</w:t></w:r></w:p>"
    )

    marker = next(place for place in _places(body) if place.slices)

    assert _covered(marker) == [
        ("t", "{{b"),
        ("noBreakHyphen", "-"),
        ("t", "c}}"),
    ]


def test_finds_both_forms_and_numbers_them_alike() -> None:
    """Checks unnamed controls before, in and after a text box."""
    body = (
        f"<w:p>{UNNAMED}</w:p>"
        + _text_box(UNNAMED + documents.paragraph_run("{{a}}"))
        + f"<w:p>{UNNAMED}</w:p>"
    )

    assert collections.Counter(
        (found.key, found.second_form) for found in _places(body)
    ) == collections.Counter(
        [
            ("control:1", False),
            ("control:2", False),
            ("name:a", False),
            ("control:2", True),
            ("name:a", True),
            ("control:3", False),
        ]
    )


def test_keeps_what_an_upload_lists() -> None:
    """Checks fields, counts and notices of a document with both forms."""
    body = _text_box(
        documents.paragraph_run("{{a}} {{") + documents.control(documents.TEXT)
    )

    scan = field_list.scan([_part(body)])

    assert [(f.root.id, f.root.occurrences) for f in scan.fields] == [
        ("name:a", 1),
        ("control:1", 1),
    ]
    assert len(scan.notices) == 1
    assert scan.place_counts == {"name:a": 2, "control:1": 2}
