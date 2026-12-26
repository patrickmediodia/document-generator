"""Tests the package that filling writes."""

import documents
import filled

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
