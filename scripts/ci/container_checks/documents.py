"""Builds the Word files that the checks upload."""

import io
import zipfile

_PACKAGE = "http://schemas.openxmlformats.org/package/2006"
_OFFICE = "http://schemas.openxmlformats.org/officeDocument/2006"
_WORD = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_MAIN_TYPE = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml."
    "document.main+xml"
)


def docx(body: str) -> bytes:
    """Builds a Word file around the XML of a document's body.

    Returns:
        The file.
    """
    parts = {
        "[Content_Types].xml": (
            f'<Types xmlns="{_PACKAGE}/content-types">'
            '<Override PartName="/word/document.xml" '
            f'ContentType="{_MAIN_TYPE}"/></Types>'
        ),
        "_rels/.rels": (
            f'<Relationships xmlns="{_PACKAGE}/relationships">'
            f'<Relationship Id="r1" Type="{_OFFICE}/relationships/'
            'officeDocument" Target="word/document.xml"/></Relationships>'
        ),
        "word/document.xml": (
            f'<w:document xmlns:w="{_WORD}"><w:body>{body}'
            "</w:body></w:document>"
        ),
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as package:
        for name, part in parts.items():
            package.writestr(name, part)
    return buffer.getvalue()


def letter(text: str) -> bytes:
    """Builds a document of one paragraph.

    Returns:
        The file.
    """
    return docx(f"<w:p><w:r><w:t>{text}</w:t></w:r></w:p>")


# A small file whose check needs several hundred megabytes of memory.
_HEAVY_PARAGRAPHS = 2_400_000


def heavy() -> bytes:
    """Builds a document that takes much memory to check.

    Returns:
        The file.
    """
    return docx("<w:p/>" * _HEAVY_PARAGRAPHS)
