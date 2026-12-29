"""Tests that each picture in a document starts as a picture."""

import gzip
import struct

import documents
import pytest

from app import api_models
from app import errors
from app.word.package import packages
from app.word.package import xml_reading

Code = api_models.ErrorCode
_R = (
    "xmlns:r="
    '"http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
)
_V = 'xmlns:v="urn:schemas-microsoft-com:vml"'
_MS = "http://schemas.microsoft.com/office/"
_HDPHOTO = f"{_MS}2007/relationships/hdphoto"
_THUMBNAIL = (
    "http://schemas.openxmlformats.org/package/2006/relationships/"
    "metadata/thumbnail"
)
_CHART = "application/vnd.openxmlformats-officedocument.drawingml.chart+xml"
_PDF = b"%PDF-1.4\n1 0 obj\n<< >>\nendobj\n%%EOF\n"
_EMF = struct.pack("<II32x4sI", 1, 88, b" EMF", 0x10000)
_WMF = b"\x01\x00\x09\x00\x00\x03" + b"\0" * 12
_PLACEABLE = b"\xd7\xcd\xc6\x9a" + b"\0" * 18
_SVG = b'<svg xmlns="http://www.w3.org/2000/svg"/>'

_PICTURES = {
    "png": b"\x89PNG\r\n\x1a\n",
    "jpeg": b"\xff\xd8\xff\xe0",
    "gif-87": b"GIF87a",
    "gif-89": b"GIF89a",
    "bmp": b"BM\0\0",
    "tiff-little": b"II*\0",
    "tiff-big": b"MM\0*",
    "emf": _EMF,
    "wmf": _WMF,
    "wmf-on-disk": b"\x02" + _WMF[1:],
    "wmf-placeable": _PLACEABLE,
    "emz": gzip.compress(_EMF),
    "wmz": gzip.compress(_PLACEABLE),
    "wmz-plain-header": gzip.compress(_WMF),
    "webp": b"RIFF\x10\0\0\0WEBPVP8 ",
    "ico": b"\0\0\x01\0\x01\0",
    "pcx": b"\x0a\x05\x01\x08",
    "jp2": b"\0\0\0\x0cjP  \r\n\x87\n",
    "j2k": b"\xff\x4f\xff\x51",
    "jpeg-xr": b"II\xbc\x01",
    "svg": _SVG,
    "svg-declared": b'<?xml version="1.0"?>\n' + _SVG,
    "svg-mark": b"\xef\xbb\xbf" + _SVG,
    "svg-after-space": b" \r\n\t" + _SVG,
    "svg-utf-16": _SVG.decode().encode("utf-16"),
    "empty": b"",
}

_PNG = _PICTURES["png"]
_TEXT = b"plain text"

_OTHERS = {
    "pdf": _PDF,
    "pdf-after-a-line": b"\n" + _PDF,
    "pdf-gzip": gzip.compress(_PDF),
    "svg-gzip": gzip.compress(_SVG),
    "eps": b"%!PS-Adobe-3.0 EPSF-3.0\n",
    "eps-binary": b"\xc5\xd0\xd3\xc6" + b"\0" * 26,
    "svm": b"VCLMTF\x01\0",
    "psd": b"8BPS\0\x01",
    "video": b"\0\0\0\x18ftypmp42",
    "unknown": b"\0\1",
    "one-byte": b"B",
    "space": b" " * 100,
    "riff-sound": b"RIFF\x10\0\0\0WAVEfmt ",
    "gzip-only": b"\x1f\x8b",
    "gzip-broken": b"\x1f\x8b\x08\0" + b"\xff" * 40,
    "gzip-of-nothing": gzip.compress(b""),
    "gzip-twice": gzip.compress(gzip.compress(_EMF)),
}


def _refusal(data: bytes) -> tuple[api_models.ErrorCode, str]:
    with pytest.raises(errors.RefusedError) as caught:
        packages.open_package(data)
    return caught.value.code, caught.value.message


def _refuses_the_picture(data: bytes) -> None:
    code, message = _refusal(data)
    assert code == Code.UNSAFE_CONTENT
    assert "Replace it with a PNG or JPEG picture in Word" in message


def _with(
    content: bytes, kind: str = "image", name: str = "word/media/a.png"
) -> bytes:
    """Builds a document with one part under a label.

    Returns:
        The package's bytes.
    """
    return documents.docx(
        parts={name: content},
        links=((kind, name.removeprefix("word/")),),
        types={name: "image/png"},
    )


@pytest.mark.parametrize("kind", ["image", _HDPHOTO], ids=["image", "hdphoto"])
@pytest.mark.parametrize("content", _PICTURES.values(), ids=_PICTURES.keys())
def test_accepts_each_listed_format(content: bytes, kind: str) -> None:
    """Checks the start of each format that a picture can have."""
    assert packages.open_package(_with(content, kind))


@pytest.mark.parametrize("kind", ["image", _HDPHOTO], ids=["image", "hdphoto"])
@pytest.mark.parametrize("content", _OTHERS.values(), ids=_OTHERS.keys())
def test_refuses_every_other_start(content: bytes, kind: str) -> None:
    """Checks what only the picture's label calls a picture."""
    _refuses_the_picture(_with(content, kind))


_picture_cases = pytest.mark.parametrize(
    "content", [_PDF, _TEXT, _PNG], ids=["pdf", "text", "png"]
)


def _check_picture(data: bytes, content: bytes) -> None:
    if content == _PNG:
        assert packages.open_package(data)
    else:
        _refuses_the_picture(data)


@pytest.mark.parametrize(
    "name",
    ["word/media/a.pdf", "word/media/a.bin", "word/media/a", "custom/a.dat"],
)
@_picture_cases
def test_judges_a_picture_whatever_its_name(name: str, content: bytes) -> None:
    """Checks that neither the name nor the place decides."""
    data = documents.docx(
        parts={name: content},
        links=(("image", f"/{name}"),),
        types={name: "application/pdf"},
    )

    _check_picture(data, content)


@pytest.mark.parametrize(
    "body",
    [
        (
            f'<w:p><w:r><w:pict><v:shape {_V}><v:imagedata {_R} r:id="r0"/>'
            "</v:shape></w:pict></w:r></w:p>"
        ),
        "<w:p/>",
    ],
    ids=["older-picture", "unused"],
)
@_picture_cases
def test_judges_a_picture_however_it_is_placed(
    body: str, content: bytes
) -> None:
    """Checks an older kind of picture and one that nothing shows."""
    data = documents.docx(
        body, parts={"word/a.png": content}, links=(("image", "a.png"),)
    )

    _check_picture(data, content)


@_picture_cases
def test_judges_a_picture_in_a_header(content: bytes) -> None:
    """Checks the pictures of every part, not only the main one."""
    data = documents.docx(
        parts={
            "word/h.xml": documents.part("hdr", "<w:p/>"),
            "word/_rels/h.xml.rels": documents.relationships(("image", "a")),
            "word/a": content,
        },
        links=(("header", "h.xml"),),
    )

    _check_picture(data, content)


@pytest.mark.parametrize("name", ["word/a b.png", "word/a%20b.png"])
@_picture_cases
def test_judges_both_spellings_of_an_escaped_name(
    name: str, content: bytes
) -> None:
    """Checks two parts that one path could mean to different programs."""
    parts = {"word/a b.png": _PNG, "word/a%20b.png": _PNG}
    parts[name] = content
    data = documents.docx(parts=parts, links=(("image", "a%20b.png"),))

    _check_picture(data, content)


def test_accepts_a_picture_that_is_missing() -> None:
    """Checks a link to no part, which draws nothing."""
    data = documents.docx(links=(("image", "../NULL"),))

    assert packages.open_package(data)


@pytest.mark.parametrize(
    "content",
    [
        b'<a xmlns="urn:x"/>',
        b'<svg xmlns="urn:x"/>',
        b"<svg/>",
        b"<?xml version='1.0'?><html/>",
    ],
    ids=["other-xml", "other-namespace", "no-namespace", "web-page"],
)
def test_refuses_a_picture_in_xml_that_is_not_a_drawing(
    content: bytes,
) -> None:
    """Checks that the only XML picture is an SVG drawing."""
    _refuses_the_picture(_with(content))


@pytest.mark.parametrize(
    ("content", "named"),
    [
        (
            (
                b'<svg xmlns="http://www.w3.org/2000/svg">'
                b'<a href="javascript:alert(1)"/></svg>'
            ),
            "drawing that refers",
        ),
        (
            b'<svg xmlns="http://www.w3.org/2000/svg"><script/></svg>',
            "script",
        ),
        (b"<!DOCTYPE svg><svg/>", "document type"),
    ],
    ids=["address", "script", "type"],
)
def test_reads_a_drawing_whatever_its_name(content: bytes, named: str) -> None:
    """Checks a drawing that is named like another picture."""
    code, message = _refusal(_with(content))

    assert code == Code.UNSAFE_CONTENT
    assert named in message


def test_counts_such_a_drawing_toward_the_xml_limit() -> None:
    """Checks the size of a part that only its start marks as XML."""
    # Short texts and few elements, so that only the limit on size refuses it.
    pieces = xml_reading.MAX_XML_BYTES // 1_000_000 + 1
    drawing = (
        b'<svg xmlns="http://www.w3.org/2000/svg">'
        + (b" " * 1_000_000 + b"<g/>") * pieces
        + b"</svg>"
    )

    assert _refusal(_with(drawing))[0] == Code.CONTENTS_TOO_LARGE


@pytest.mark.parametrize(
    ("name", "links"),
    [
        ("word/a.bin", ()),
        ("word/a.bin", (("font", "a.bin"),)),
        ("word/a.bin", ((_THUMBNAIL, "a.bin"),)),
        ("word/a.xml", ()),
        ("word/_rels/a.xml.rels", ()),
        ("[Content_Types].xml", ()),
    ],
    ids=["unused", "font", "thumbnail", "named-xml", "relationships", "types"],
)
def test_refuses_a_pdf_anywhere(
    name: str, links: tuple[tuple[str, str], ...]
) -> None:
    """Checks parts that no rule takes for a picture."""
    data = documents.docx(parts={name: _PDF}, links=links)

    _refuses_the_picture(data)


def test_refuses_a_pdf_in_front_of_a_workbook() -> None:
    """Checks a part that is a good workbook and a PDF at once."""
    workbook = documents.archive({"xl/workbook.xml": "<workbook/>"})
    data = documents.docx(
        parts={
            "word/c.xml": "<c/>",
            "word/_rels/c.xml.rels": documents.relationships(
                ("package", "a.xlsx")
            ),
            "word/a.xlsx": _PDF + workbook,
        },
        links=(("chart", "c.xml"),),
        types={"word/c.xml": _CHART},
    )

    _refuses_the_picture(data)
