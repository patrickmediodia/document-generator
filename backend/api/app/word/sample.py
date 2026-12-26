"""Builds the document that shows whether checking works.

The checking program reads it to warm up, and the app checks it at start.
"""

import io
import zipfile

from app.word import markup
from app.word import media_types


def build() -> bytes:
    """Builds a small document with every kind of field.

    Returns:
        The file.
    """
    # Without the braces that element names need around them.
    word = markup.WORD.strip("{}")
    checkbox = markup.WORD_2010.strip("{}")
    package = "http://schemas.openxmlformats.org/package/2006"
    office = "http://schemas.openxmlformats.org/officeDocument/2006"
    controls = "".join(
        f'<w:sdt><w:sdtPr><w:tag w:val="{tag}"/>{kind}</w:sdtPr>'
        "<w:sdtContent><w:r><w:t>x</w:t></w:r></w:sdtContent></w:sdt>"
        for tag, kind in (
            ("date", "<w:date/>"),
            ("choice", '<w:comboBox><w:listItem w:value="a"/></w:comboBox>'),
            ("checkbox", "<c:checkbox/>"),
        )
    )
    parts = {
        "[Content_Types].xml": (
            f'<Types xmlns="{package}/content-types">'
            '<Override PartName="/word/document.xml" ContentType="'
            f'{media_types.MAIN_PARTS[0]}"/></Types>'
        ),
        "_rels/.rels": (
            f'<Relationships xmlns="{package}/relationships">'
            f'<Relationship Id="r1" Type="{office}/relationships/'
            'officeDocument" Target="word/document.xml"/></Relationships>'
        ),
        "word/document.xml": (
            f'<w:document xmlns:w="{word}" xmlns:c="{checkbox}"><w:body>'
            f"<w:p><w:r><w:t>{{{{text}}}}</w:t></w:r>{controls}</w:p>"
            "</w:body></w:document>"
        ),
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as output:
        for name, part in parts.items():
            output.writestr(name, part)
    return buffer.getvalue()
