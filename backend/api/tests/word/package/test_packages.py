"""Tests which uploaded packages are opened and which are refused."""

import io
import pathlib
import posixpath
import socket
import tracemalloc
import typing
import warnings
import zipfile
import zlib

import documents
from lxml import etree
import pytest

from app import api_models
from app import errors
from app.word.package import packages

Code = api_models.ErrorCode
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _text(root: etree._Element) -> str:
    return "".join(node.text or "" for node in root.iter(f"{W}t"))


def _refusal(data: bytes) -> api_models.ErrorCode:
    with pytest.raises(errors.RefusedError) as caught:
        packages.open_package(data)
    assert caught.value.message
    return caught.value.code


def test_returns_body_then_headers_footers_and_notes() -> None:
    """Checks which parts can hold fields, and their order."""
    names = (
        "footer1",
        "endnotes",
        "header10",
        "header2",
        "footnotes",
        "styles",
    )
    data = documents.docx(
        documents.paragraph("body"),
        parts={
            f"word/{name}.xml": documents.part("hdr", documents.paragraph(name))
            for name in names
        },
        links=tuple(
            (name.rstrip("0123456789"), f"{name}.xml") for name in names
        ),
    )

    found = [_text(root) for root in packages.open_package(data)]

    assert found == [
        "body",
        "header2",
        "header10",
        "footer1",
        "footnotes",
        "endnotes",
    ]


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"plain text",
        b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1 old .doc or password-protected",
        b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + documents.docx(),
    ],
    ids=["empty", "text", "compound-file", "compound-file-holding-a-zip"],
)
def test_refuses_files_that_are_not_zip_packages(data: bytes) -> None:
    """Checks files that are not Word documents, whatever they are called."""
    assert _refusal(data) == Code.NOT_WORD_DOCUMENT


def _repeated_entry() -> bytes:
    buffer = io.BytesIO(documents.docx())
    with zipfile.ZipFile(buffer, "a") as output, warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        output.writestr("word/Document.xml", "<a/>")
    return buffer.getvalue()


def _changed_content() -> bytes:
    data = documents.docx(
        documents.paragraph("before"), compression=zipfile.ZIP_STORED
    )
    return data.replace(b"before", b"beforf")


def _false_size(size: int) -> bytes:
    return documents.patch_entry(
        documents.docx(), "word/document.xml", 24, size.to_bytes(4, "little")
    )


def _understated(data: bytes, name: str) -> bytes:
    """Makes an entry of 100 bytes declare 10, with the checksum of those.

    Returns:
        The changed archive, which zipfile alone reads without complaint.
    """
    for offset, number in ((24, 10), (16, zlib.crc32(b"x" * 10))):
        data = documents.patch_entry(
            data, name, offset, number.to_bytes(4, "little")
        )
    return data


@pytest.mark.parametrize(
    "data",
    [
        documents.docx()[:300],
        _repeated_entry(),
        _changed_content(),
        _false_size(10),
        _false_size(5_000),
        _understated(
            documents.docx(parts={"word/media/a.png": b"x" * 100}),
            "word/media/a.png",
        ),
        documents.docx(compression=zipfile.ZIP_BZIP2),
        documents.docx("<w:p>"),
        documents.docx(links=(("header", "header1.xml"),)),
        documents.docx(parts={"word/media/a.png": b"x"})[:-30],
    ],
    ids=[
        "truncated",
        "repeated-entry",
        "false-crc",
        "size-too-small",
        "size-too-large",
        "size-and-checksum-of-the-start",
        "unusual-compression",
        "bad-xml",
        "missing-header",
        "cut-directory",
    ],
)
def test_refuses_damaged_packages(data: bytes) -> None:
    """Checks that a damaged package is reported as damaged."""
    assert _refusal(data) == Code.DAMAGED_FILE


def test_refuses_packages_protected_with_a_password() -> None:
    """Checks an encrypted entry."""
    data = documents.patch_entry(
        documents.docx(), "word/document.xml", 8, b"\x01\x00"
    )

    assert _refusal(data) == Code.NOT_WORD_DOCUMENT


@pytest.mark.parametrize(
    "data",
    [
        documents.archive({"notes.txt": "hello"}),
        documents.archive({"[Content_Types].xml": documents.content_types({})}),
        documents.docx(parts={"_rels/.rels": documents.relationships()}),
        documents.docx(
            parts={
                "_rels/.rels": documents.relationships(
                    (
                        (
                            "http://purl.oclc.org/ooxml/officeDocument/"
                            "relationships/officeDocument"
                        ),
                        "word/document.xml",
                    )
                )
            }
        ),
        documents.docx(main_type="application/vnd.ms-excel.sheet.main+xml"),
        documents.docx(
            parts={
                "word/document.xml": '<document xmlns="http://purl.oclc.org/'
                'ooxml/wordprocessingml/main"/>'
            }
        ),
    ],
    ids=[
        "plain-zip",
        "no-relationships",
        "no-main-part",
        "strict-relationships",
        "not-a-word-main-part",
        "strict-namespace",
    ],
)
def test_refuses_other_zip_packages(data: bytes) -> None:
    """Checks zip files that are not transitional Word documents."""
    assert _refusal(data) == Code.NOT_WORD_DOCUMENT


def test_accepts_templates() -> None:
    """Checks the main content type of a .dotx file."""
    data = documents.docx(
        documents.paragraph("body"), main_type=documents.TEMPLATE_MAIN
    )

    assert [_text(root) for root in packages.open_package(data)] == ["body"]


def _with_entries(count: int) -> bytes:
    fixed = 3
    return documents.docx(
        parts={f"word/media/{n}.bin": b"" for n in range(count - fixed)}
    )


def _expanded(total: int) -> bytes:
    used = sum(
        entry.file_size
        for entry in zipfile.ZipFile(io.BytesIO(documents.docx())).infolist()
    )
    return documents.docx(parts={"word/media/a.bin": bytes(total - used)})


def _xml_total(total: int) -> bytes:
    """Builds a package whose XML parts have the given size in all.

    Returns:
        The package's bytes.
    """
    used = sum(
        entry.file_size
        for entry in zipfile.ZipFile(io.BytesIO(documents.docx())).infolist()
    )
    share = (total - used) // 4
    return documents.docx(
        parts={
            f"customXml/item{n}.xml": "<a>" + "x" * (size - 7) + "</a>"
            for n, size in enumerate([share] * 3 + [total - used - 3 * share])
        }
    )


@pytest.mark.parametrize(
    "data",
    [
        _with_entries(2_001),
        _expanded(100 * 1024 * 1024 + 1),
        _xml_total(20 * 1024 * 1024 + 1),
    ],
    ids=["entries", "expanded", "xml-in-total"],
)
def test_refuses_packages_over_a_limit(data: bytes) -> None:
    """Checks each size limit."""
    assert _refusal(data) == Code.CONTENTS_TOO_LARGE


@pytest.mark.parametrize(
    "data",
    [
        _with_entries(2_000),
        _expanded(100 * 1024 * 1024),
        _xml_total(20 * 1024 * 1024),
    ],
    ids=["entries", "expanded", "xml-in-total"],
)
def test_accepts_packages_at_a_limit(data: bytes) -> None:
    """Checks that the limits themselves are allowed."""
    assert len(packages.open_package(data)) == 1


@pytest.mark.parametrize(
    "data",
    [
        documents.docx(
            main_type="application/vnd.ms-word.document.macroEnabled.main+xml"
        ),
        documents.docx(
            main_type="application/vnd.ms-word.template.macroEnabledTemplate."
            "main+xml"
        ),
        documents.docx(parts={"word/vbaProject.bin": b"x"}),
        documents.docx(
            parts={"word/macros.bin": b"x"},
            types={"word/macros.bin": "application/vnd.ms-office.vbaProject"},
        ),
        documents.docx(
            links=(
                (
                    (
                        "http://schemas.microsoft.com/office/2006/"
                        "relationships/vbaProject"
                    ),
                    "code.bin",
                ),
            )
        ),
    ],
    ids=["docm", "dotm", "project-name", "project-type", "relationship"],
)
def test_refuses_anything_with_macros(data: bytes) -> None:
    """Checks each way a package can carry macros."""
    assert _refusal(data) == Code.CONTAINS_MACROS


_ENTITIES = '<!ENTITY a "aaaaaaaaaa">' + "".join(
    f'<!ENTITY {name} "{f"&{previous};" * 10}">'
    for previous, name in zip("abcdefgh", "bcdefghi", strict=True)
)


@pytest.mark.parametrize(
    "data",
    [
        documents.docx(parts={"customXml/item1.xml": "<!DOCTYPE a><a/>"}),
        documents.docx(
            parts={
                "customXml/item1.xml": (
                    '<!DOCTYPE a SYSTEM "http://x/a.dtd"><a/>'
                )
            }
        ),
        documents.docx(
            parts={"customXml/item1.xml": "<!DOCTYPE a><a/>".encode("utf-16")}
        ),
        documents.docx(
            parts={
                "word/document.xml": f"<!DOCTYPE w:document [{_ENTITIES}]>"
                + documents.part("document", "<w:body>&i;</w:body>")
            }
        ),
        documents.docx(
            parts={
                "customXml/item1.xml": f"<!DOCTYPE a [{_ENTITIES}]><a b='&i;'/>"
            }
        ),
        documents.docx(
            parts={"word/media/a.svg": "<!DOCTYPE svg><svg/>"},
            types={"word/media/a.svg": "image/svg+xml"},
        ),
        documents.docx(parts={"[Content_Types].xml": "<!DOCTYPE a><a/>"}),
        documents.docx(parts={"word/_rels/x.xml.rels": "<!DOCTYPE a><a/>"}),
    ],
    ids=[
        "unused-part",
        "external-definition",
        "utf-16",
        "nested-entities",
        "entities-in-attribute",
        "xml-by-content-type",
        "content-types",
        "relationships",
    ],
)
def test_refuses_type_declarations(data: bytes) -> None:
    """Checks every XML part for a document type declaration."""
    assert _refusal(data) == Code.UNSAFE_CONTENT


@pytest.mark.parametrize(
    "xml",
    ["<a>" + "x" * 10_000_001 + "</a>", "<a>" * 300 + "</a>" * 300],
    ids=["text-too-long", "nested-too-deeply"],
)
def test_refuses_xml_beyond_the_parser_limits(xml: str) -> None:
    """Checks the limits that protect the parser."""
    data = documents.docx(parts={"customXml/item1.xml": xml})

    assert _refusal(data) == Code.CONTENTS_TOO_LARGE


_PACKAGE = "application/vnd.openxmlformats-officedocument.package"
_CHART = "application/vnd.openxmlformats-officedocument.drawingml.chart+xml"
_MS = "http://schemas.microsoft.com/office/2006/relationships/"


@pytest.mark.parametrize(
    "data",
    [
        documents.docx(links=(("oleObject", "embeddings/a.bin"),)),
        documents.docx(links=(("control", "activeX/activeX1.xml"),)),
        documents.docx(links=((_MS + "activeXControlBinary", "a.bin"),)),
        documents.docx(links=(("aFChunk", "chunk.html"),)),
        documents.docx(
            parts={"word/embeddings/a.bin": b"x"},
            types={
                "word/embeddings/a.bin": "application/vnd.openxmlformats-"
                "officedocument.oleObject"
            },
        ),
        documents.docx(
            parts={"word/activeX/a.bin": b"x"},
            types={"word/activeX/a.bin": "application/vnd.ms-office.activeX"},
        ),
        documents.docx('<w:p><o:OLEObject Type="Embed"/></w:p>'),
    ],
    ids=[
        "ole",
        "activex",
        "activex-binary",
        "file-chunk",
        "ole-type",
        "activex-type",
        "ole-element",
    ],
)
def test_refuses_embedded_objects(data: bytes) -> None:
    """Checks OLE, ActiveX and imported file chunks."""
    assert _refusal(data) == Code.UNSAFE_CONTENT


@pytest.mark.parametrize(
    "kind",
    ["image", "package", "attachedTemplateX", "frame", "subDocument"],
)
def test_refuses_external_links(kind: str) -> None:
    """Checks linked content outside the package."""
    data = documents.docx(links=((kind, "file:///etc/passwd", "External"),))

    assert _refusal(data) == Code.UNSAFE_CONTENT


def test_accepts_hyperlinks_and_the_attached_template() -> None:
    """Checks the two external links that fetch nothing on their own."""
    data = documents.docx(
        links=(
            ("hyperlink", "https://example.com/", "External"),
            ("attachedTemplate", "file:///C:/Templates/a.dotx", "External"),
        )
    )

    assert len(packages.open_package(data)) == 1


def _workbook(parts: dict[str, str]) -> bytes:
    return documents.archive(parts)


def _chart(
    workbook: bytes, name: str = "Microsoft_Excel_Worksheet.xlsx"
) -> bytes:
    return documents.docx(
        parts={
            "word/charts/chart1.xml": "<chart/>",
            "word/charts/_rels/chart1.xml.rels": documents.relationships(
                ("package", f"../embeddings/{name}")
            ),
            f"word/embeddings/{name}": workbook,
        },
        links=(("chart", "charts/chart1.xml"),),
        types={"word/charts/chart1.xml": _CHART},
    )


def test_accepts_a_chart_with_an_embedded_workbook() -> None:
    """Checks the ordinary way Word stores a chart's data."""
    data = _chart(_workbook({"xl/workbook.xml": "<workbook/>"}))

    assert len(packages.open_package(data)) == 1


@pytest.mark.parametrize(
    ("data", "code"),
    [
        (
            documents.docx(
                links=(("package", "embeddings/a.xlsx"),),
                parts={"word/embeddings/a.xlsx": _workbook({"a": "b"})},
            ),
            Code.UNSAFE_CONTENT,
        ),
        (_chart(b"x", "object.bin"), Code.UNSAFE_CONTENT),
        (_chart(b"not a workbook"), Code.UNSAFE_CONTENT),
        (
            _chart(_workbook({"xl/vbaProject.bin": "x"})),
            Code.CONTAINS_MACROS,
        ),
        (_chart(_workbook({"a": "b"}), "book.xlsm"), Code.CONTAINS_MACROS),
    ],
    ids=[
        "outside-a-chart",
        "not-a-workbook-name",
        "not-a-workbook",
        "workbook-with-macros",
        "macro-workbook",
    ],
)
def test_refuses_other_embedded_packages(
    data: bytes, code: api_models.ErrorCode
) -> None:
    """Checks that only an ordinary chart workbook may be embedded."""
    assert _refusal(data) == code


def _mark(kind: str) -> str:
    return f'<w:r><w:fldChar w:fldCharType="{kind}"/></w:r>'


def _code(*pieces: str) -> str:
    return "".join(f"<w:r><w:instrText>{p}</w:instrText></w:r>" for p in pieces)


def _complex_field(*pieces: str) -> str:
    return "".join(
        (
            "<w:p>",
            _mark("begin"),
            _code(*pieces),
            _mark("separate"),
            _mark("end"),
            "</w:p>",
        )
    )


def _simple_field(instruction: str) -> str:
    return f"<w:p><w:fldSimple w:instr='{instruction}'/></w:p>"


@pytest.mark.parametrize(
    "body",
    [
        _simple_field(' INCLUDEPICTURE "http://x/a.png" '),
        _simple_field("includetext a.docx"),
        _complex_field(" DDEAUTO cmd "),
        _complex_field(" DDE cmd "),
        _complex_field(" INCLU", "DEPICTURE http://x "),
        _complex_field(" LINK Excel.Sheet.12 a.xlsx "),
        _complex_field(" IMPORT a.png "),
        _complex_field(" INCLUDE a.docx "),
        _complex_field(" DATABASE \\d a.mdb "),
        _complex_field(" RD chapter.docx "),
        # A field nested inside another one.
        "".join(
            (
                "<w:p>",
                _mark("begin"),
                _code(" IF 1 = 1 "),
                _mark("begin"),
                _code(" INCLUDETEXT a "),
                _mark("end"),
                _mark("end"),
                "</w:p>",
            )
        ),
        # A field code that crosses paragraphs and is never closed.
        "".join(
            (
                "<w:p>",
                _mark("begin"),
                _code(" INCLUDE"),
                "</w:p><w:p>",
                _code("TEXT a "),
                "</w:p>",
            )
        ),
    ],
)
def test_refuses_field_codes_that_reach_outside(body: str) -> None:
    """Checks Word fields that fetch or run outside content."""
    assert _refusal(documents.docx(body)) == Code.UNSAFE_CONTENT


def test_refuses_field_codes_in_any_part() -> None:
    """Checks parts that are not scanned for fields."""
    data = documents.docx(
        parts={
            "word/comments.xml": documents.part(
                "comments", _simple_field("DDE a")
            )
        }
    )

    assert _refusal(data) == Code.UNSAFE_CONTENT


def test_accepts_ordinary_field_codes() -> None:
    """Checks fields that only use the document itself."""
    body = (
        _simple_field(" PAGE ")
        + _complex_field(' HYPERLINK "http://example.com/INCLUDETEXT" ')
        + _complex_field(" SECTIONPAGES ")
        + _complex_field(" MERGEFIELD Link ")
        + _complex_field(" MACROBUTTON NoMacro [Click here] ")
    )

    assert len(packages.open_package(documents.docx(body))) == 1


def test_reading_opens_no_connection_or_file(tmp_path: pathlib.Path) -> None:
    """Checks that references in a document are never followed."""
    secret = tmp_path / "secret.txt"
    secret.write_text("{{leaked}}", encoding="utf-8")
    with socket.create_server(("127.0.0.1", 0)) as server:
        server.setblocking(False)
        url = f"http://127.0.0.1:{server.getsockname()[1]}/a"
        for declaration in (
            f'<!DOCTYPE w:document SYSTEM "{url}">',
            f'<!DOCTYPE w:document [<!ENTITY e SYSTEM "{secret.as_uri()}">]>',
            f'<!DOCTYPE w:document [<!ENTITY % e SYSTEM "{url}"> %e;]>',
        ):
            data = documents.docx(
                parts={
                    "word/document.xml": declaration
                    + documents.part("document", "<w:body/>")
                }
            )
            assert _refusal(data) == Code.UNSAFE_CONTENT
        assert (
            _refusal(documents.docx(links=(("image", url, "External"),)))
            == Code.UNSAFE_CONTENT
        )

        with pytest.raises(BlockingIOError):
            server.accept()


def _patched_workbook(offset: int, number: int) -> bytes:
    """Builds a workbook with one field of an unread entry overwritten.

    Returns:
        The workbook.
    """
    workbook = _workbook({"xl/worksheets/sheet1.xml": "x" * 100})
    return documents.patch_entry(
        workbook,
        "xl/worksheets/sheet1.xml",
        offset,
        number.to_bytes(4, "little"),
    )


@pytest.mark.parametrize(
    "workbook",
    [
        _patched_workbook(24, 10),
        _understated(_workbook({"a": "x" * 100}), "a"),
        _patched_workbook(24, 5_000),
        _patched_workbook(16, 0),
    ],
    ids=[
        "size-too-small",
        "size-and-checksum-of-the-start",
        "size-too-large",
        "false-checksum",
    ],
)
def test_refuses_a_workbook_with_a_damaged_entry(workbook: bytes) -> None:
    """Checks entries that nothing else in the check reads."""
    assert _refusal(_chart(workbook)) == Code.DAMAGED_FILE


def test_checks_a_workbook_once_however_often_it_is_linked(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Checks charts that share one workbook and name it in several ways."""
    workbook = "word/embeddings/a.xlsx"
    targets = documents.relationships(
        ("package", "../embeddings/a.xlsx"),
        ("package", "../embeddings/a.xlsx"),
        ("package", "/word/embeddings/A.xlsx"),
    )
    data = documents.docx(
        parts={
            workbook: _workbook({"a": "b"}),
            **{f"word/charts/chart{n}.xml": "<chart/>" for n in (1, 2)},
            **{f"word/charts/_rels/chart{n}.xml.rels": targets for n in (1, 2)},
        },
        types={f"word/charts/chart{n}.xml": _CHART for n in (1, 2)},
    )
    opened: list[str] = []
    real = zipfile.ZipFile.open

    def record(
        archive: zipfile.ZipFile,
        name: str | zipfile.ZipInfo,
        mode: typing.Literal["r", "w"] = "r",
    ) -> typing.IO[bytes]:
        opened.append(name if isinstance(name, str) else name.filename)
        return real(archive, name, mode)

    monkeypatch.setattr(zipfile.ZipFile, "open", record)

    packages.open_package(data)

    # To find damage, to see how it starts and to look inside.
    assert opened.count(workbook) == 3


def test_does_not_copy_a_content_type_for_each_entry() -> None:
    """Checks a long content type that many entries share."""
    size = 1024 * 1024
    types = documents.content_types(
        {"word/document.xml": documents.MAIN}
    ).replace(
        "</Types>",
        f'<Default Extension="bin" ContentType="{"A" * size}"/></Types>',
    )
    data = documents.docx(
        parts={
            "[Content_Types].xml": types,
            **{f"word/media/{n}.bin": b"" for n in range(100)},
        }
    )

    tracemalloc.start()
    try:
        packages.open_package(data)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()

    assert peak < 20 * size


def test_does_not_split_a_long_part_name_for_each_link(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Checks that a source's folder is worked out once, not for each link."""
    folder = "w/" * 5_000
    main = f"{folder}document.xml"
    data = documents.archive(
        {
            "[Content_Types].xml": documents.content_types(
                {main: documents.MAIN}
            ),
            "_rels/.rels": documents.relationships(("officeDocument", main)),
            main: documents.part("document", "<w:body/>"),
            f"{folder}_rels/document.xml.rels": documents.relationships(
                *(("image", "a.png"),) * 500
            ),
        }
    )
    lengths: list[int] = []
    real = posixpath.dirname

    def record(path: str) -> str:
        lengths.append(len(path))
        return real(path)

    monkeypatch.setattr(posixpath, "dirname", record)

    assert len(packages.open_package(data)) == 1
    assert sum(lengths) < 20 * len(main)


def test_does_not_resolve_a_long_part_name_for_each_link(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Checks many links from a part with a long name."""
    folder = "w/" * 5_000
    main = f"{folder}document.xml"
    links = documents.relationships(
        *(("image", "a.png"),) * 500, *(("header", "header.xml"),) * 500
    )
    data = documents.archive(
        {
            "[Content_Types].xml": documents.content_types(
                {main: documents.MAIN}
            ),
            "_rels/.rels": documents.relationships(("officeDocument", main)),
            main: documents.part("document", "<w:body/>"),
            f"{folder}header.xml": documents.part("hdr", "<w:p/>"),
            f"{folder}_rels/document.xml.rels": links,
        }
    )
    lengths: list[int] = []
    real = posixpath.normpath

    def record(path: str) -> str:
        lengths.append(len(path))
        return real(path)

    monkeypatch.setattr(posixpath, "normpath", record)

    assert len(packages.open_package(data)) == 2
    assert sum(lengths) < 10 * len(main)
