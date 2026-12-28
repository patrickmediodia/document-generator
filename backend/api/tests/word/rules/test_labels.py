"""Tests that each part of a document is used as what it is labelled."""

import documents
import pytest

from app import api_models
from app import errors
from app.word.package import packages

Code = api_models.ErrorCode
_R = (
    "xmlns:r="
    '"http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
)
_STRICT = 'xmlns:s="http://purl.oclc.org/ooxml/wordprocessingml/main"'
_CHUNK = f'<w:altChunk {_R} r:id="r0"/>'


def _refuses(data: bytes, named: str) -> None:
    with pytest.raises(errors.RefusedError) as caught:
        packages.open_package(data)
    assert caught.value.code == Code.UNSAFE_CONTENT
    assert named in caught.value.message


@pytest.mark.parametrize(
    "body",
    [
        _CHUNK,
        f"<w:tbl><w:tr><w:tc>{_CHUNK}<w:p/></w:tc></w:tr></w:tbl>",
        f"<mc:AlternateContent><mc:Fallback>{_CHUNK}</mc:Fallback>"
        "</mc:AlternateContent>",
        f'<s:altChunk {_STRICT} {_R} r:id="r0"/>',
        f'<w:subDoc {_R} r:id="r0"/>',
        f'<w:r><w:object><w:control {_R} r:id="r0"/></w:object></w:r>',
        f'<s:control {_STRICT} {_R} r:id="r0"/>',
    ],
    ids=[
        "chunk",
        "in-a-cell",
        "in-a-fallback",
        "strict-chunk",
        "sub-document",
        "control",
        "strict-control",
    ],
)
def test_refuses_imported_files_and_controls(body: str) -> None:
    """Checks elements that bring in another file, however they are placed."""
    data = documents.docx(body, links=(("image", "a.html"),))

    _refuses(data, "imported file")


@pytest.mark.parametrize("kind", ["image", "customXml", "hyperlink", "chart"])
def test_refuses_an_imported_file_under_any_label(kind: str) -> None:
    """Checks that the relationship's type does not decide."""
    data = documents.docx(_CHUNK, links=((kind, "a.html"),))

    _refuses(data, "imported file")
