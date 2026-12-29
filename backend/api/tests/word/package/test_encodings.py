"""Tests which encodings an XML part of a document can be in."""

import codecs

import documents
import pytest

from app import api_models
from app import errors
from app.word.package import packages

_ROOT = documents.relationships()
_MARK = codecs.BOM_UTF8


def _declared(encoding: str, space: str = " ") -> str:
    return f'<?xml version="1.0"{space}encoding="{encoding}"?>'


_COMMENT = '<!-- encoding="ISO-8859-1" -->'


def _listed(data: bytes) -> bytes:
    """Builds a document whose own relationship list is these bytes.

    Returns:
        The package's bytes.
    """
    return documents.docx(parts={"word/_rels/document.xml.rels": data})


_ACCEPTED = {
    "nothing-declared": _ROOT.encode(),
    "mark": _MARK + _ROOT.encode(),
    "declared": (_declared("UTF-8") + _ROOT).encode(),
    "mark-and-declared": _MARK + (_declared("utf-8") + _ROOT).encode(),
    "single-quotes": (
        "<?xml version='1.0' encoding='UTF-8'?>" + _ROOT
    ).encode(),
    "declared-then-a-comment": (_declared("UTF-8") + _COMMENT + _ROOT).encode(),
    "utf-16": _ROOT.encode("utf-16"),
    "utf-16-declared": (_declared("UTF-16") + _ROOT).encode("utf-16"),
    "utf-16-big-endian": codecs.BOM_UTF16_BE
    + (_declared("UTF-16") + _ROOT).encode("utf-16-be"),
}

_REFUSED = {
    "declared-after-a-line": (_declared("UTF-8", "\n") + _ROOT).encode(),
    "declared-after-spaces": (_declared("UTF-8", " " * 600) + _ROOT).encode(),
    "mark-other": _MARK + (_declared("ISO-8859-1") + _ROOT).encode(),
    **{
        f"mark-other-after-{name}": _MARK
        + (_declared("ISO-8859-1", space) + _ROOT).encode()
        for name, space in (
            ("spaces", " " * 600),
            ("cr", "\r"),
            ("crlf", "\r\n"),
            ("lf", "\n"),
        )
    },
    **{
        name: (_declared(name) + _ROOT).encode()
        for name in ("ISO-8859-1", "windows-1252", "US-ASCII", "UTF-16")
    },
    "name-that-starts-as-utf-8": (_declared("UTF-8.1") + _ROOT).encode(),
    "comment": (_COMMENT + _ROOT).encode(),
    "mark-comment": _MARK + (_COMMENT + _ROOT).encode(),
    "comment-after-a-declaration": (
        '<?xml version="1.0"?>' + _COMMENT + _ROOT
    ).encode(),
    "comment-without-a-space": (
        _COMMENT.replace(" encoding", "encoding") + _ROOT
    ).encode(),
    "utf-16-declared-as-utf-8": (_declared("UTF-8") + _ROOT).encode("utf-16"),
    **{
        f"{codec}-{encoding}": (
            (_declared(encoding) if encoding else "") + _ROOT
        ).encode(codec)
        for codec in (
            "utf-16-le",
            "utf-16-be",
            "utf-32",
            "utf-32-le",
            "utf-32-be",
        )
        for encoding in ("", "UTF-8", "UTF-16")
    },
}


def _refusal(data: bytes) -> api_models.ErrorCode:
    with pytest.raises(errors.RefusedError) as caught:
        packages.open_package(data)
    return caught.value.code


@pytest.mark.parametrize("part", _ACCEPTED.values(), ids=_ACCEPTED.keys())
def test_accepts_utf_8_and_marked_utf_16(part: bytes) -> None:
    """Checks the ways in which Word and others write XML."""
    assert packages.open_package(_listed(part))


@pytest.mark.parametrize("part", _REFUSED.values(), ids=_REFUSED.keys())
def test_refuses_a_part_that_could_be_read_two_ways(part: bytes) -> None:
    """Checks another encoding, and anything that seems to name one."""
    assert _refusal(_listed(part)) == api_models.ErrorCode.DAMAGED_FILE


def test_refuses_two_readings_of_a_picture_name() -> None:
    """Checks a mark beside another encoding, which names two parts."""
    listed = documents.relationships(("image", "\u00e9.png"))
    data = documents.docx(
        parts={
            "word/_rels/document.xml.rels": _MARK
            + (_declared("ISO-8859-1") + listed).encode(),
            "word/\u00e9.png": b"\x89PNG\r\n\x1a\n",
            "word/\u00c3\u00a9.png": b"%PDF-1.4\n",
        }
    )

    assert _refusal(data) == api_models.ErrorCode.DAMAGED_FILE
