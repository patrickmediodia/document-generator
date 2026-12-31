"""Exercises the isolated check and blank fill before measuring page one."""

import base64
import io
import subprocess
import sys
import zipfile

from app.word import fill
from app.word import results
from app.word import sample
from app.word.filling import prepare


def section(width: str, height: int, orientation: str = "portrait") -> str:
    """Returns a Word section in twips."""
    return (
        f'<w:sectPr><w:pgSz w:w="{width}" w:h="{height}" '
        f'w:orient="{orientation}"/>'
        '<w:pgMar w:top="720" w:left="720" w:right="720" w:bottom="720"/>'
        "</w:sectPr>"
    )


def edge_marks() -> str:
    """Returns identical narrow black bars flush with each Letter edge."""
    letter_width, letter_height = 612, 792
    thickness, length, offset = 1.5, 36, 160
    bars = (
        (0, offset, thickness, length),
        (letter_width - thickness, offset, thickness, length),
        (offset, 0, length, thickness),
        (offset, letter_height - thickness, length, thickness),
    )
    return "".join(
        '<w:r><w:pict><v:rect xmlns:v="urn:schemas-microsoft-com:vml" '
        'style="position:absolute;mso-position-horizontal-relative:page;'
        "mso-position-vertical-relative:page;"
        f"margin-left:{x}pt;margin-top:{y}pt;"
        f'width:{width}pt;height:{height}pt" '
        'stroked="f" fillcolor="#000000"/></w:pict></w:r>'
        for x, y, width, height in bars
    )


def _package(document_xml: str) -> bytes:
    """Returns a Word upload with page backgrounds enabled."""
    stream = io.BytesIO()
    with (
        zipfile.ZipFile(io.BytesIO(sample.build())) as source,
        zipfile.ZipFile(stream, "w") as doc,
    ):
        doc.writestr("_rels/.rels", source.read("_rels/.rels"))
        doc.writestr(
            "[Content_Types].xml",
            source.read("[Content_Types].xml").replace(
                b"</Types>",
                b'<Default Extension="rels" ContentType="application/vnd'
                b'.openxmlformats-package.relationships+xml"/>'
                b'<Override PartName="/word/settings.xml"'
                b' ContentType="application/vnd.openxmlformats-officedocument'
                b'.wordprocessingml.settings+xml"/></Types>',
            ),
        )
        doc.writestr(
            "word/_rels/document.xml.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org'
            '/package/2006/relationships">'
            '<Relationship Id="r1" Type="http://schemas.openxmlformats'
            '.org/officeDocument/2006/relationships/settings"'
            ' Target="settings.xml"/></Relationships>',
        )
        doc.writestr(
            "word/settings.xml",
            '<w:settings xmlns:w="http://schemas.openxmlformats.org'
            '/wordprocessingml/2006/main"><w:displayBackgroundShape/>'
            "</w:settings>",
        )
        doc.writestr("word/document.xml", document_xml)
    return stream.getvalue()


def fixture(
    layout: str, extra: str = "", *, split: bool = False, paper: str = ""
) -> bytes:
    """Returns a two-page Word upload containing saved fields to blank.

    Args:
        layout: Section XML for the first page.
        extra: Additional runs for a dynamic field test.
        split: Starts a new Letter section instead of a page break.
        paper: "white" or "paper" for edge marks, empty for text markers.
    """
    background = '<w:background w:color="FFF2CC"/>' if paper == "paper" else ""
    top, bottom = ("", "") if paper else ("FIRST", "STATIC")
    first_section = layout if split else ""
    final_section = section("12240", 15840) if split else layout
    page_break = "" if split else '<w:r><w:br w:type="page"/></w:r>'

    document_xml = (
        '<w:document xmlns:w="http://schemas.openxmlformats.org'
        '/wordprocessingml/2006/main">'
        f"{background}<w:body><w:p>"
        '<w:r><w:rPr><w:color w:val="FF0000"/><w:sz w:val="48"/>'
        f"</w:rPr><w:t>{top}</w:t></w:r>"
        "<w:r><w:t>{{placeholder}}</w:t></w:r>"
        '<w:sdt><w:sdtPr><w:tag w:val="client"/><w:text/></w:sdtPr>'
        '<w:sdtContent><w:r><w:rPr><w:color w:val="0000FF"/></w:rPr>'
        "<w:t>PRIVATE</w:t></w:r></w:sdtContent></w:sdt>"
        f"{edge_marks() if paper else extra}</w:p><w:p>"
        f'<w:pPr><w:spacing w:before="6000"/>{first_section}</w:pPr>'
        '<w:r><w:rPr><w:color w:val="008000"/>'
        f'<w:sz w:val="40"/></w:rPr><w:t>{bottom}</w:t></w:r>'
        f'{page_break}</w:p><w:p><w:r><w:rPr><w:color w:val="0000FF"/>'
        '<w:sz w:val="48"/></w:rPr><w:t>LAST</w:t></w:r></w:p>'
        f"{final_section}</w:body></w:document>"
    )
    return _package(document_xml)


def isolated(code: list[str], data: bytes) -> bytes:
    """Returns one isolated worker's result."""
    return subprocess.check_output(
        [sys.executable, "-B", *code], input=data, timeout=10
    )


def blank(data: bytes) -> bytes:
    """Returns the gallery recipe's one blank fill."""
    scan = results.Accepted.model_validate_json(
        isolated(["-m", "app.word.check"], data)
    )
    if not any(
        getattr(field.root, "start", None) == "PRIVATE" for field in scan.fields
    ):
        sys.exit("fixture needs a saved field")
    order = prepare.gallery(scan)
    if any(order.values.values()):
        sys.exit("expected empty answers")
    return isolated(["-m", "app.word.fill"], fill.request(data, order))


def _controls() -> str:
    """Returns saved choices with a deliberately misleading unchecked glyph."""
    items = (
        ('<w:date w:fullDate="2034-04-02T00:00:00Z"/>', "April"),
        (
            (
                '<w:dropDownList w:lastValue="A"><w:listItem w:value="A"/>'
                "</w:dropDownList>"
            ),
            "A",
        ),
        ("<w:showingPlcHdr/><w:comboBox/>", "Pick one"),
        (
            (
                '<w14:checkbox xmlns:w14="http://schemas.microsoft.com/office/'
                'word/2010/wordml"><w14:checked w14:val="1"/>'
                '<w14:uncheckedState w14:val="2612"/></w14:checkbox>'
            ),
            "☒",
        ),
    )
    return '<w:r><w:t xml:space="preserve">  </w:t></w:r>' + "".join(
        f"<w:sdt><w:sdtPr>{kind}</w:sdtPr><w:sdtContent>"
        f"<w:r><w:t>{saved}</w:t></w:r></w:sdtContent></w:sdt>"
        for kind, saved in items
    )


def _cases() -> dict[str, tuple[bytes, bytes]]:
    """Returns uploads paired with expected twips or empty bytes to skip."""
    normal = section("12240", 15840)
    wide = section("15840", 12240, "landscape")
    continuous = wide.replace(
        "<w:sectPr>", '<w:sectPr><w:type w:val="continuous"/>'
    )
    date_field = (
        '<w:fldSimple w:instr="DATE"><w:r><w:t>SAVED</w:t></w:r></w:fldSimple>'
    )
    page_field = (
        '<w:r><w:fldChar w:fldCharType="begin"/><w:instrText>PAGE'
        '</w:instrText><w:fldChar w:fldCharType="separate"/>'
        '<w:t>SAVED</w:t><w:fldChar w:fldCharType="end"/></w:r>'
    )
    cases = {
        "controls": (fixture(normal, _controls()), b"12240 15840"),
        "wide": (fixture(wide), b"15840 12240"),
        "narrow": (fixture(section("5760", 11520)), b"5760 11520"),
        "sections": (fixture(wide, split=True), b"15840 12240"),
        "missing": (fixture(""), b""),
        "two": (fixture(normal + wide), b""),
        "ambiguous": (fixture(section("12240", 15840, "landscape")), b""),
        "continuous": (fixture(continuous, split=True), b""),
        "date": (fixture(normal, date_field), b""),
        "page": (fixture(normal, page_field), b""),
    }
    for invalid in ("0", "-1", "NaN", "inf", "31681", "1", "012240", "100mm"):
        cases[invalid] = (fixture(section(invalid, 15840)), b"")
    for label in ("white", "paper"):
        cases[label] = (fixture(normal, paper=label), b"12240 15840")
    return cases


def main() -> None:
    """Pipes only checked synthetic blanks with verified dimensions."""
    for label, (upload, expected) in _cases().items():
        document = blank(upload)
        measured = isolated(["-m", "app.word.sizing"], document)
        print(label, measured or "skip", file=sys.stderr)
        if measured != expected:
            sys.exit(f"unexpected first page size for {label}")
        if measured:
            print(
                label if label in ("white", "paper", "controls") else "safe",
                measured.decode(),
                base64.b64encode(document).decode(),
                flush=True,
            )


if __name__ == "__main__":
    main()
