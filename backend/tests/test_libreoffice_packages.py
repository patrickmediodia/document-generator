"""Tests what LibreOffice writes in a package that Word writes otherwise."""

import documents

from app import api_models
from app.word import check
from app.word import results

_CORE = (
    "http://schemas.openxmlformats.org/officedocument/2006/relationships/"
    "metadata/core-properties"
)
_PROPERTIES = (
    '<cp:coreProperties xmlns:dc="http://purl.org/dc/elements/1.1/" '
    'xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/'
    'core-properties"><dc:title>{{title_name}}</dc:title></cp:coreProperties>'
)


def _examine(mode: str = "Internal") -> results.Result:
    """Checks a package whose core properties are related as LibreOffice does.

    Returns:
        The answer.
    """
    relationships = documents.relationships(
        ("officeDocument", "word/document.xml"),
        (_CORE, "docProps/core.xml", mode),
    )
    parts = {"_rels/.rels": relationships, "docProps/core.xml": _PROPERTIES}
    return check.examine(
        documents.docx(documents.paragraph("{{client}}"), parts=parts)
    )


def test_takes_its_core_properties_and_reads_their_names() -> None:
    """Checks that the file is accepted."""
    scan = _examine()

    assert isinstance(scan, results.Accepted), scan
    assert "\u201ctitle_name\u201d" in scan.notices[0].message


def test_refuses_such_properties_from_outside() -> None:
    """Checks that they are judged as the usual ones are."""
    refused = _examine("External")

    assert isinstance(refused, results.Refused)
    assert refused.code == api_models.ErrorCode.UNSAFE_CONTENT
