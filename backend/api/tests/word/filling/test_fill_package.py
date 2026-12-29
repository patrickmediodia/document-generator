"""Tests the package that filling writes."""

import io
import struct
import zipfile
import zlib

import documents
import filled
import pytest

from app.word.package import packages

LINKS = (("settings", "settings.xml"), ("styles", "styles.xml"))
TEMPLATE_LINK = documents.relationships(
    ("attachedTemplate", "file:///C:/a.dotx", "External")
)


def _template(main_type: str = documents.TEMPLATE_MAIN) -> bytes:
    return documents.docx(
        documents.paragraph("{{a}}"),
        parts={
            "word/settings.xml": documents.part(
                "settings",
                '<w:attachedTemplate xmlns:r="http://schemas.openxmlformats.'
                'org/officeDocument/2006/relationships" r:id="r0"/><w:zoom/>',
            ),
            "word/_rels/settings.xml.rels": TEMPLATE_LINK,
            "word/styles.xml": documents.part("styles", "") + "<!-- kept -->",
            "word/header1.xml": documents.part("hdr", "<w:p/>"),
            "word/media/image.bin": b"\x00\x01",
        },
        links=(*LINKS, ("header", "header1.xml")),
        main_type=main_type,
    )


def test_always_writes_an_ordinary_document() -> None:
    """Checks a template and the link to an attached template."""
    data = filled.fill(_template(), {"name:a": "x"})

    types = filled.entries(data)["[Content_Types].xml"].decode()
    assert documents.MAIN in types
    assert documents.TEMPLATE_MAIN not in types
    settings = filled.part(data, "word/settings.xml")
    assert not filled.find(settings, "w:attachedTemplate")
    assert filled.find(settings, "w:zoom")
    rels = filled.entries(data)["word/_rels/settings.xml.rels"]
    assert b"attachedTemplate" not in rels


def test_copies_every_other_part_byte_for_byte() -> None:
    """Checks what holds no field, list, relationship or setting."""
    source = _template(documents.MAIN)

    before = filled.entries(source)
    after = filled.entries(filled.fill(source, {"name:a": "x"}))

    assert list(after) == list(before)
    changed = {name for name in before if before[name] != after[name]}
    assert changed == {
        "word/document.xml",
        "word/settings.xml",
        "word/_rels/settings.xml.rels",
    }


def test_gives_the_same_bytes_each_time() -> None:
    """Checks that the result holds no time of filling."""
    source = _template()

    assert filled.fill(source, {}) == filled.fill(source, {})


def test_the_result_passes_the_upload_checks() -> None:
    """Checks what filling writes with the checks of an upload."""
    data = filled.fill(_template(), {"name:a": "x"})

    assert packages.open_package(data)


def _renamed_by_a_field() -> bytes:
    """Builds an archive whose Unicode path field renames its main part.

    Returns:
        The archive's bytes.
    """
    written = documents.docx(documents.paragraph("GOOD {{a}}"))
    named, renamed = "word/other.xml", "word/document.xml"
    field = renamed.encode()
    buffer = io.BytesIO()
    with (
        zipfile.ZipFile(io.BytesIO(written)) as source,
        zipfile.ZipFile(buffer, "w") as output,
    ):
        for entry in source.infolist():
            copied = zipfile.ZipInfo(entry.filename)
            if entry.filename == renamed:
                copied = zipfile.ZipInfo(named)
                checksum = zlib.crc32(named.encode())
                copied.extra = struct.pack(
                    "<HHBI", 0x7075, 5 + len(field), 1, checksum
                )
                copied.extra += field
            output.writestr(copied, source.read(entry))
    return buffer.getvalue()


def _with_two_directories() -> bytes:
    """Puts one whole archive after another.

    Returns:
        The bytes, which two programs can read in two ways.
    """
    return documents.docx(documents.paragraph("OTHER {{a}}")) + documents.docx(
        documents.paragraph("GOOD {{a}}")
    )


@pytest.mark.parametrize(
    "source",
    [_renamed_by_a_field(), _with_two_directories()],
    ids=["renaming-field", "two-directories"],
)
def test_writes_one_plain_archive_of_what_was_read(source: bytes) -> None:
    """Checks that only one reading of an odd archive reaches what is made."""
    data = filled.fill(source, {"name:a": "x"})

    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        entries = archive.infolist()
        assert [entry.orig_filename for entry in entries] == [
            "[Content_Types].xml",
            "_rels/.rels",
            "word/document.xml",
        ]
        assert not any(entry.extra or entry.comment for entry in entries)
    # One directory and three entries, with nothing before or between them.
    assert data.startswith(b"PK\x03\x04")
    assert data.count(b"PK\x05\x06") == 1
    assert data.count(b"PK\x03\x04") == len(entries)
    text = filled.entries(data)["word/document.xml"]
    assert b"GOOD x" in text
    assert b"OTHER" not in text
