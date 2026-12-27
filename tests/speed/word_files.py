"""Makes up the Word files that the measurements use."""

from collections.abc import Callable
import io
import random
import zipfile

from container_checks import documents

_WORDS = "The tenant pays the rent on the first day of each month in advance."
_PARAGRAPHS_PER_PAGE = 25
_OFFICE_2010 = "http://schemas.microsoft.com/office/word/2010/wordml"
_MATH = "http://schemas.openxmlformats.org/officeDocument/2006/math"
# Word files nest up to 256 levels, and the document itself takes some.
_DEPTH = 230


def _run(text: str) -> str:
    return f'<w:r><w:t xml:space="preserve">{text}</w:t></w:r>'


def _paragraph(content: str) -> str:
    return f"<w:p>{content}</w:p>"


def _control(kind: str, tag: str, content: str = "") -> str:
    # A check box that holds more than its symbol is no field.
    held = content or _run("\u2610" if kind == _CHECKBOX else "Shown")
    return (
        f'<w:sdt><w:sdtPr><w:tag w:val="{tag}"/>{kind}</w:sdtPr>'
        f"<w:sdtContent>{held}</w:sdtContent></w:sdt>"
    )


def _date(picture: str) -> str:
    return f'<w:date><w:dateFormat w:val="{picture}"/></w:date>'


_CHECKBOX = f'<w14:checkbox xmlns:w14="{_OFFICE_2010}"/>'
_LIST = (
    '<w:dropDownList><w:listItem w:displayText="Leeds" w:value="1"/>'
    '<w:listItem w:displayText="Taguig" w:value="2"/></w:dropDownList>'
)
_BOOKMARK = '<w:bookmarkStart w:id="1" w:name="b"/>'
_KINDS = ("<w:text/>", _date("d MMMM yyyy"), _LIST, _CHECKBOX)


def ordinary(fields: int, pages: int, heading: str = "Contract") -> bytes:
    """Builds a letter or contract with fields of every kind.

    Returns:
        The file.
    """
    text = _paragraph(_run(_WORDS)) * (pages * _PARAGRAPHS_PER_PAGE)
    controls = "".join(
        _paragraph(
            _run(f"Field {number}: ")
            + _control(_KINDS[number % len(_KINDS)], f"field {number}")
        )
        for number in range(fields)
    )
    return documents.docx(_paragraph(_run(heading)) + controls + text)


def _with_pictures(megabytes: int) -> bytes:
    """Adds what a document full of photos holds, which does not compress.

    Returns:
        The file.
    """
    file = io.BytesIO(ordinary(20, 5))
    with zipfile.ZipFile(file, "a") as package:
        for number in range(megabytes):
            name = f"word/media/image{number}.jpeg"
            package.writestr(name, random.randbytes(1024**2))
    return file.getvalue()


def _with_name(content: str) -> bytes:
    return documents.docx(_paragraph(_run("{{name}}")) + content)


def _nested(content: str) -> str:
    start = "".join(
        f'<w:ins w:id="{level}" w:author="a">' for level in range(_DEPTH)
    )
    return _paragraph(start + content + "</w:ins>" * _DEPTH)


def _text_box(content: str) -> str:
    return _paragraph(
        f"<w:r><w:pict><w:txbxContent>{content}</w:txbxContent></w:pict></w:r>"
    )


def _codes(count: int) -> str:
    begin, end = (
        f'<w:r><w:fldChar w:fldCharType="{kind}"/></w:r>'
        for kind in ("begin", "end")
    )
    code = "<w:r><w:instrText> PAGE </w:instrText></w:r>"
    return _paragraph((begin + code + end) * count)


# Each makes one thing a given number of times. Some are ordinary in a long
# document, and some are made to be slow.
REPEATED: dict[str, Callable[[int], bytes]] = {
    "pages of text": lambda count: ordinary(100, count),
    "megabytes of pictures": _with_pictures,
    "one name in many places": lambda count: _with_name(
        _paragraph(_run("{{name}}")) * count
    ),
    "names in one paragraph": lambda count: _with_name(
        _paragraph(_run("{{name}} ") * count)
    ),
    "checkboxes": lambda count: documents.docx(
        _paragraph(_control(_CHECKBOX, "box")) * count
    ),
    "ways to write a date": lambda count: documents.docx(
        "".join(
            _paragraph(_control(_date(f"d MMMM yyyy '{number}'"), "date"))
            for number in range(count)
        )
    ),
    "Word fields": lambda count: _with_name(_codes(count)),
    "empty runs": lambda count: _with_name(_paragraph("<w:r/>" * count)),
    "empty runs in a name": lambda count: documents.docx(
        _paragraph(_run("{{na") + "<w:r/>" * count + _run("me}}"))
    ),
    "deep bookmarks in a text box": lambda count: documents.docx(
        _control(
            "<w:text/>",
            "text",
            _text_box(_nested(_BOOKMARK * count)),
        )
    ),
    "deep controls": lambda count: _with_name(
        _nested(_control("<w:text/>", "text") * count)
    ),
    "brackets in an equation": lambda count: _with_name(
        _paragraph(
            f'<m:oMath xmlns:m="{_MATH}">'
            + "<m:d><m:e/></m:d>" * count
            + "</m:oMath>"
        )
    ),
}
