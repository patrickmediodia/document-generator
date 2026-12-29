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
_CUSTOM = f"{_MS}2007/relationships/customData"
_THUMBNAIL = (
    "http://schemas.openxmlformats.org/package/2006/relationships/"
    "metadata/thumbnail"
)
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


@pytest.mark.parametrize(
    "name",
    ["word/media/a.pdf", "word/media/a.bin", "word/media/a", "custom/a.dat"],
)
def test_judges_a_picture_whatever_its_name(name: str) -> None:
    """Checks that neither the name nor the place decides."""
    data = documents.docx(
        parts={name: _PDF},
        links=(("image", f"/{name}"),),
        types={name: "application/pdf"},
    )

    _refuses_the_picture(data)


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
def test_refuses_a_pdf_picture_however_it_is_placed(body: str) -> None:
    """Checks an older kind of picture and one that nothing shows."""
    data = documents.docx(
        body, parts={"word/a.png": _PDF}, links=(("image", "a.png"),)
    )

    _refuses_the_picture(data)


def test_refuses_a_pdf_picture_in_a_header() -> None:
    """Checks the pictures of every part, not only the main one."""
    data = documents.docx(
        parts={
            "word/h.xml": documents.part("hdr", "<w:p/>"),
            "word/_rels/h.xml.rels": documents.relationships(("image", "a")),
            "word/a": _PDF,
        },
        links=(("header", "h.xml"),),
    )

    _refuses_the_picture(data)


def test_judges_both_spellings_of_an_escaped_name() -> None:
    """Checks two parts that one path could mean to different programs."""
    data = documents.docx(
        parts={"word/a b.png": _PICTURES["png"], "word/a%20b.png": _PDF},
        links=(("image", "a%20b.png"),),
    )

    _refuses_the_picture(data)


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


_EMBEDDERS = ["embedRegular", "embedBold", "embedItalic", "embedBoldItalic"]
_OWN = [
    *(("font", element) for element in _EMBEDDERS),
    ("printerSettings", "printerSettings"),
]
# A workbook outside a chart is refused before this, so it has its own test.
_UNREAD = ["font", "printerSettings", _CUSTOM, _THUMBNAIL] + [
    "http://schemas.openxmlformats.org/package/2006/relationships/"
    f"digital-signature/{name}"
    for name in ("origin", "certificate")
]
_DRAWN = {
    "chart": (
        '<c:chart xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/'
        f'chart" {_R} r:id="r0"/>'
    ),
    **{
        f"diagram-{name}": (
            '<dgm:relIds xmlns:dgm="http://schemas.openxmlformats.org/'
            f'drawingml/2006/diagram" {_R} r:{name}="r0"/>'
        )
        for name in ("dm", "lo", "qs", "cs")
    },
    "picture": f'<v:imagedata {_V} {_R} r:id="r0"/>',
    "movie": (
        '<a:videoFile xmlns:a="http://schemas.openxmlformats.org/drawingml/'
        f'2006/main" {_R} r:link="r0"/>'
    ),
}


def _used(body: str, kind: str) -> bytes:
    return documents.docx(
        body,
        parts={"word/a.bin": b"<a/>"},
        links=((kind, "a.bin"),),
        types={"word/a.bin": "application/octet-stream"},
    )


@pytest.mark.parametrize("body", _DRAWN.values(), ids=_DRAWN.keys())
@pytest.mark.parametrize(
    "kind", _UNREAD, ids=[kind.rpartition("/")[2] for kind in _UNREAD]
)
def test_refuses_a_part_that_no_rule_reads_in_a_drawing(
    kind: str, body: str
) -> None:
    """Checks charts, diagrams and pictures under each unread label."""
    code, message = _refusal(_used(body, kind))

    assert code == Code.UNSAFE_CONTENT
    assert "labelled" in message


def _chart(body: str) -> bytes:
    """Builds a chart with a workbook that something in it names.

    Returns:
        The package's bytes.
    """
    chart = (
        '<c:chartSpace xmlns:c="http://schemas.openxmlformats.org/drawingml/'
        f'2006/chart" {_R}>{body}</c:chartSpace>'
    )
    kind = "application/vnd.openxmlformats-officedocument.drawingml.chart+xml"
    return documents.docx(
        parts={
            "word/charts/c.xml": chart,
            "word/charts/_rels/c.xml.rels": documents.relationships(
                ("package", "a.xlsx")
            ),
            "word/charts/a.xlsx": documents.archive(
                {"xl/workbook.xml": "<workbook/>"}
            ),
        },
        links=(("chart", "charts/c.xml"),),
        types={"word/charts/c.xml": kind},
    )


@pytest.mark.parametrize("body", _DRAWN.values(), ids=_DRAWN.keys())
def test_refuses_a_workbook_in_a_drawing(body: str) -> None:
    """Checks the one place that can hold a workbook."""
    code, message = _refusal(_chart(body))

    assert code == Code.UNSAFE_CONTENT
    assert "labelled" in message


def test_accepts_a_workbook_as_the_data_of_a_chart() -> None:
    """Checks the element made for it."""
    body = f'<c:externalData {_R} r:id="r0"/>'

    assert packages.open_package(_chart(body))


@pytest.mark.parametrize(("kind", "element"), _OWN)
def test_accepts_such_a_part_with_the_element_made_for_it(
    kind: str, element: str
) -> None:
    """Checks fonts and printer settings."""
    data = documents.docx(
        f'<w:{element} {_R} r:id="r0"/>',
        parts={"word/a.bin": b"\0\1"},
        links=((kind, "a.bin"),),
    )

    assert packages.open_package(data)


def _diagram(
    kind: str, own: str = "", data_name: str = "word/diagrams/data.xml"
) -> bytes:
    """Builds a diagram whose data names its drawing in the document's list.

    Args:
        kind: The label of the drawing.
        own: The type of a relationship of the data part with the same ID.
        data_name: The name of the data part.

    Returns:
        The package's bytes.
    """
    data = (
        '<dgm:dataModel xmlns:dgm="http://schemas.openxmlformats.org/'
        'drawingml/2006/diagram"><dsp:dataModelExt xmlns:dsp="http://schemas.'
        'microsoft.com/office/drawing/2008/diagram" relId="r1"/>'
        "</dgm:dataModel>"
    )
    parts: dict[str, str | bytes] = {
        data_name: data,
        "word/drawing.bin": b"<a/>",
    }
    if own:
        folder, _, base = data_name.rpartition("/")
        parts[f"{folder}/_rels/{base}.rels"] = documents.relationships(
            ("hyperlink", "#a"), (own, "picture.png")
        )
    return documents.docx(
        _DRAWN["diagram-dm"],
        parts=parts,
        links=(
            ("diagramData", data_name.removeprefix("word/")),
            (kind, "drawing.bin"),
        ),
        types={"word/drawing.bin": "application/octet-stream"},
    )


@pytest.mark.parametrize(
    "kind", _UNREAD, ids=[kind.rpartition("/")[2] for kind in _UNREAD]
)
def test_refuses_a_diagram_drawing_under_an_unread_label(kind: str) -> None:
    """Checks the one name that a diagram's data gives in the document."""
    code, message = _refusal(_diagram(kind))

    assert code == Code.UNSAFE_CONTENT
    assert "labelled" in message


@pytest.mark.parametrize("own", ["", "image"], ids=["alone", "same-id-own"])
def test_accepts_a_diagram_with_its_drawing(own: str) -> None:
    """Checks that the data's own pictures do not stand for its drawing."""
    data = _diagram(f"{_MS}2007/relationships/diagramDrawing", own)

    assert packages.open_package(data)
