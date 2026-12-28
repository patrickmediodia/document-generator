"""Tests that a part's name and the paths to it are read in one way only."""

import documents
import pytest

from app import api_models
from app import errors
from app.word.package import packages

Code = api_models.ErrorCode


def _refuses(data: bytes, named: str) -> None:
    with pytest.raises(errors.RefusedError) as caught:
        packages.open_package(data)
    assert caught.value.code == Code.UNSAFE_CONTENT
    assert named in caught.value.message


# Each leads one reader or another to a different part, or can.
_UNPLAIN = [
    "x//../h.bin",
    "x/.//../h.bin",
    "x//./../h.bin",
    "x/y//../../h.bin",
    "x//y/../../h.bin",
    "x/y/..//../h.bin",
    "x/../h.bin",
    "./h.bin",
    ".//h.bin",
    "h.bin/",
    "h.bin/.",
    "../../h.bin",
    "/word/x/../h.bin",
    "..\\word\\h.bin",
    "h.bin#x",
    "h.bin?x",
    "h%2Ebin",
    "h%41.bin",
    "h .bin",
    "h.bin&#9;",
    "h\u00e9.bin",
    "h.bin;x",
    "",
    "_rels/h.bin",
    "x/_RELS/h.bin",
    "x/_rels",
]


def _found_by(way: str, target: str) -> bytes:
    """Builds a document that reaches a part by one of the ways there are.

    Returns:
        The package's bytes.
    """
    if way == "main":
        return documents.archive(
            {
                "[Content_Types].xml": documents.content_types(
                    {"word/h.bin": documents.MAIN}
                ),
                "_rels/.rels": documents.relationships(
                    ("officeDocument", f"word/{target}")
                ),
                "word/h.bin": documents.part("document", "<w:body/>"),
            }
        )
    kind = {"header": "header", "footnotes": "footnotes", "type": "numbering"}
    return documents.docx(
        parts={"word/h.bin": documents.part("hdr", "<w:p/>")},
        links=((kind[way], target),),
    )


@pytest.mark.parametrize("way", ["header", "main", "footnotes", "type"])
@pytest.mark.parametrize("target", _UNPLAIN)
def test_refuses_a_target_that_is_not_written_plainly(
    way: str, target: str
) -> None:
    """Checks that only a target read alike by every program is followed."""
    with pytest.raises(errors.RefusedError):
        packages.open_package(_found_by(way, target))


@pytest.mark.parametrize("kind", ["image", "comments", "numbering"])
@pytest.mark.parametrize(
    "target",
    [
        "x//../h.bin",
        "x/../h.bin",
        "./h.bin",
        "../../h.bin",
        "h.bin#x",
    ],
)
def test_names_an_unplain_target_as_the_reason(kind: str, target: str) -> None:
    """Checks the message, with a part that nothing else refuses."""
    data = documents.docx(links=((kind, target),))

    _refuses(data, "labelled")


@pytest.mark.parametrize(
    "target",
    ["media\\a.png", "a?b", "media//a.png", "..", "/../a.png"],
    ids=["backslash", "query", "empty-step", "no-name", "above-the-top"],
)
def test_refuses_an_unplain_path_to_a_part_that_is_not_xml(
    target: str,
) -> None:
    """Checks the rules that hold whatever the part is."""
    _refuses(documents.docx(links=(("image", target),)), "labelled")


@pytest.mark.parametrize("kind", ["comments", "numbering"])
def test_names_a_folder_for_relationships_as_the_reason(kind: str) -> None:
    """Checks a name that LibreOffice reads no part through."""
    data = documents.docx(links=((kind, "x/_rels/h.bin"),))

    _refuses(data, "labelled")


@pytest.mark.parametrize(
    ("kind", "target"),
    [
        ("numbering", "/word/a_b-1.xml"),
        ("customXml", "../customXml/item1.xml"),
        ("image", "media/%C3%BC%201.png"),
        ("image", "/word/media/a.png"),
        ("image", "../NULL"),
    ],
)
def test_accepts_a_plainly_written_target(kind: str, target: str) -> None:
    """Checks the spellings that documents use."""
    assert packages.open_package(documents.docx(links=((kind, target),)))


@pytest.mark.parametrize(
    "name",
    [
        "word//h.bin",
        "word///h.bin",
        "/word/h.bin",
        "./word/h.bin",
        "word/x/../h.bin",
        "word\\h.bin",
    ],
)
def test_refuses_an_entry_whose_name_is_not_plain(name: str) -> None:
    """Checks names that a program could take for another part's."""
    with pytest.raises(errors.RefusedError) as caught:
        packages.open_package(documents.docx(parts={name: "<a/>"}))
    assert caught.value.code == Code.DAMAGED_FILE


def test_accepts_an_entry_for_a_folder() -> None:
    """Checks the entries that some programs add for folders."""
    assert packages.open_package(documents.docx(parts={"word/": b""}))
