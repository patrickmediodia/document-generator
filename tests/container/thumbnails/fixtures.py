"""Makes the gallery's copy of synthetic uploads and measures page one."""

import base64
import io
import subprocess
import sys
import zipfile

from app.word import fill
from app.word import results
from app.word import sample
from app.word.filling import order

_MAIN = "http://schemas.openxmlformats.org"
_NAMESPACES = (
    f'xmlns:w="{_MAIN}/wordprocessingml/2006/main" '
    f'xmlns:r="{_MAIN}/officeDocument/2006/relationships" '
    'xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml"'
)
_RELATIONSHIPS = f"{_MAIN}/officeDocument/2006/relationships/"
_TYPES = "application/vnd.openxmlformats-officedocument."
_STORE = "{11111111-2222-3333-4444-555555555555}"


def section(
    width: str, height: int, orientation: str = "portrait", footer: str = ""
) -> str:
    """Returns a Word section in twips."""
    return (
        f'<w:sectPr>{footer}<w:pgSz w:w="{width}" w:h="{height}" '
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


def _relationships(*targets: tuple[str, str]) -> str:
    items = "".join(
        f'<Relationship Id="r{number}" Type="{_RELATIONSHIPS}{kind}" '
        f'Target="{target}"/>'
        for number, (kind, target) in enumerate(targets, 1)
    )
    return (
        f'<Relationships xmlns="{_MAIN}/package/2006/relationships">'
        f"{items}</Relationships>"
    )


def _extra_types() -> bytes:
    """Returns the content types that the sample does not declare."""
    parts = (
        ("word/comments.xml", "wordprocessingml.comments"),
        ("word/settings.xml", "wordprocessingml.settings"),
        ("word/footer1.xml", "wordprocessingml.footer"),
        ("customXml/itemProps1.xml", "customXmlProperties"),
    )
    return (
        '<Default Extension="rels" ContentType="application/vnd'
        '.openxmlformats-package.relationships+xml"/>'
        + "".join(
            f'<Override PartName="/{name}" ContentType="{_TYPES}{kind}+xml"/>'
            for name, kind in parts
        )
        + "</Types>"
    ).encode()


def _package(document_xml: str, footer: str) -> bytes:
    """Returns a Word upload with backgrounds, a footer and stored data."""
    stream = io.BytesIO()
    with (
        zipfile.ZipFile(io.BytesIO(sample.build())) as source,
        zipfile.ZipFile(stream, "w") as doc,
    ):
        doc.writestr("_rels/.rels", source.read("_rels/.rels"))
        doc.writestr(
            "[Content_Types].xml",
            source.read("[Content_Types].xml").replace(
                b"</Types>", _extra_types()
            ),
        )
        doc.writestr(
            "word/_rels/document.xml.rels",
            _relationships(
                ("settings", "settings.xml"),
                ("footer", "footer1.xml"),
                ("customXml", "../customXml/item1.xml"),
                ("comments", "comments.xml"),
            ),
        )
        doc.writestr(
            "word/comments.xml",
            f"<w:comments {_NAMESPACES}>{_COMMENT}</w:comments>",
        )
        doc.writestr(
            "word/settings.xml",
            f"<w:settings {_NAMESPACES}><w:displayBackgroundShape/>"
            "</w:settings>",
        )
        doc.writestr(
            "word/footer1.xml", f"<w:ftr {_NAMESPACES}>{footer}</w:ftr>"
        )
        doc.writestr("customXml/item1.xml", "<data><v>STORED</v></data>")
        doc.writestr(
            "customXml/_rels/item1.xml.rels",
            _relationships(("customXmlProps", "itemProps1.xml")),
        )
        doc.writestr(
            "customXml/itemProps1.xml",
            f'<ds:datastoreItem ds:itemID="{_STORE}" xmlns:ds="{_MAIN}'
            '/officeDocument/2006/customXml"/>',
        )
        doc.writestr("word/document.xml", document_xml)
    return stream.getvalue()


# The comparison tells the static text from the uploaded values by color.
_RED, _GREEN, _MAGENTA = "FF0000", "008000", "FF00FF"
_BLUE, _BLACK = "0000FF", "000000"


def _run(text: str, color: str = _BLUE, size: int = 32) -> str:
    return (
        f'<w:r><w:rPr><w:color w:val="{color}"/><w:sz w:val="{size}"/></w:rPr>'
        f'<w:t xml:space="preserve">{text}</w:t></w:r>'
    )


_SPACE = _run(" ")
_COMMENT_TEXT = _run("COMMENTTEXT", _MAGENTA)
_COMMENT = (
    '<w:comment w:id="1" w:author="COMMENTAUTHOR">'
    f"<w:p>{_COMMENT_TEXT}</w:p></w:comment>"
)


def _control(kind: str, shown: str) -> str:
    return (
        f"{_SPACE}<w:sdt><w:sdtPr>{kind}</w:sdtPr>"
        f"<w:sdtContent>{_run(shown)}</w:sdtContent></w:sdt>"
    )


def _mark(kind: str, data: str = "") -> str:
    return f'<w:r><w:fldChar w:fldCharType="{kind}">{data}</w:fldChar></w:r>'


def _field(code: str, saved: str = "", data: str = "") -> str:
    instruction = code.replace('"', "&quot;")
    return (
        _SPACE
        + _mark("begin", data)
        + f'<w:r><w:instrText xml:space="preserve">{instruction}'
        "</w:instrText></w:r>" + _mark("separate") + _run(saved) + _mark("end")
    )


def _controls() -> str:
    """Returns controls whose settings differ from the text that they hold."""
    return "".join(
        (
            _control('<w:date w:fullDate="2001-01-01T00:00:00Z"/>', "APRIL"),
            _control(
                '<w:dropDownList w:lastValue="A"><w:listItem w:value="A"/>'
                '<w:listItem w:value="SECOND"/></w:dropDownList>',
                "SECOND",
            ),
            _control(
                '<w14:checkbox><w14:checked w14:val="1"/>'
                '<w14:uncheckedState w14:val="2610"/></w14:checkbox>',
                "\u2612",
            ),
            _control(
                '<w:dataBinding w:xpath="/data[1]/v[1]" '
                f'w:storeItemID="{_STORE}"/><w:text/>',
                "SHOWN",
            ),
        )
    )


def _fields() -> str:
    """Returns saved results that Writer would otherwise work out again."""
    form = '<w:ffData><w:name w:val="{}"/><w:enabled/>{}</w:ffData>'
    ticked = '<w:checkBox><w:sizeAuto/><w:default w:val="1"/></w:checkBox>'
    listed = '<w:ddList><w:listEntry w:val="CHOSEN"/></w:ddList>'
    return "".join(
        (
            _field("TIME", "09:15"),
            _field("REF gone", "CLAUSE"),
            _field("TOC \\o", "CONTENTS"),
            _field('HYPERLINK "https://example.com"', "LINK"),
            _field("FORMTEXT", "TYPED", form.format("t", "<w:textInput/>")),
            _field("FORMCHECKBOX", data=form.format("c", ticked)),
            _field("FORMDROPDOWN", data=form.format("d", listed)),
        )
    )


def fixture(
    layout: str,
    extra: str = "",
    *,
    split: bool = False,
    paper: str = "",
    footer: str = "<w:p/>",
) -> bytes:
    """Returns a two-page Word upload containing fields and saved values.

    Args:
        layout: Section XML for the first page.
        extra: Additional runs of the first paragraph.
        split: Starts a new Letter section instead of a page break.
        paper: "white" or "paper" for edge marks alone, empty for text.
        footer: Paragraphs of the footer.
    """
    background = '<w:background w:color="FFF2CC"/>' if paper == "paper" else ""
    first_section = layout if split else ""
    final_section = section("12240", 15840) if split else layout
    page_break = "" if split else '<w:r><w:br w:type="page"/></w:r>'
    # On bare paper the control holds a zero-width space. It draws nothing,
    # while an empty control would be a box.
    top, value, bottom = (
        ("", "\u200b", "") if paper else ("FIRST", "PRIVATE", "STATIC")
    )
    marker = "" if paper else _run(" {{placeholder}}")
    kept = (
        '<w:sdt><w:sdtPr><w:tag w:val="client"/><w:text/></w:sdtPr>'
        f"<w:sdtContent>{_run(value)}</w:sdtContent></w:sdt>"
    )

    last = _run("LAST", _MAGENTA, 48)
    document_xml = (
        f"<w:document {_NAMESPACES}>{background}<w:body><w:p>"
        f"{_run(top, _RED, 48)}{marker}{_SPACE}{kept}"
        f"{edge_marks() if paper else extra}</w:p><w:p>"
        f'<w:pPr><w:spacing w:before="6000"/>{first_section}</w:pPr>'
        f"{_run(bottom, _GREEN, 40)}{page_break}</w:p>"
        f"<w:p>{last}</w:p>"
        f"{final_section}</w:body></w:document>"
    )
    return _package(document_xml, footer)


_LETTER_PAGE = section("12240", 15840)


def offer() -> bytes:
    """Returns a one-page offer letter with filled controls and a marker."""
    paragraphs = (
        _run("Offer of employment", _BLACK, 40),
        _run("Dear {{name}},", _BLACK),
        _run("We offer you the post of", _BLACK)
        + _control("<w:text/>", "Engineer"),
        _run("starting", _BLACK)
        + _control(
            '<w:date w:fullDate="2034-04-02T00:00:00Z"/>', "2 April 2034"
        ),
        _run("Contract", _BLACK) + _control("<w:dropDownList/>", "Permanent"),
        _control("<w14:checkbox/>", "\u2612") + _run(" Relocation", _BLACK),
        _run("ending", _BLACK)
        + _control(
            '<w:alias w:val="End"/><w:date/><w:showingPlcHdr/>',
            "Click or tap to enter a date.",
        ),
    )
    body = "".join(f"<w:p>{runs}</w:p>" for runs in paragraphs)
    return _package(
        f"<w:document {_NAMESPACES}><w:body>{body}"
        f"{_LETTER_PAGE}</w:body></w:document>",
        "<w:p/>",
    )


def _review() -> bytes:
    """Returns an upload with what a reviewer or a damaged file leaves."""
    commented = (
        f'{_SPACE}<w:commentRangeStart w:id="1"/>{_run("NOTED")}'
        '<w:commentRangeEnd w:id="1"/>'
        '<w:r><w:commentReference w:id="1"/></w:r>'
    )
    deleted = (
        f'{_SPACE}<w:del w:id="2" w:author="EDITOR"><w:r><w:rPr>'
        '<w:sz w:val="32"/></w:rPr><w:delText>DELETED</w:delText></w:r></w:del>'
    )
    hidden = (
        f'{_SPACE}<w:r><w:rPr><w:vanish/><w:color w:val="{_MAGENTA}"/>'
        "</w:rPr><w:t>HIDDENTEXT</w:t></w:r>"
    )
    shown = _run("DAMAGED")
    damaged = (
        f"{_SPACE}<w:sdt><w:sdtPr><w:text/></w:sdtPr>"
        f"<w:sdtContent>{shown}</w:sdtContent><w:sdtContent/></w:sdt>"
    )
    return fixture(_LETTER_PAGE, commented + deleted + hidden + damaged)


def isolated(code: list[str], data: bytes) -> bytes:
    """Returns one isolated worker's result."""
    return subprocess.check_output(
        [sys.executable, "-B", *code], input=data, timeout=10
    )


def gallery_copy(data: bytes) -> bytes:
    """Returns the copy that the gallery exports."""
    results.Accepted.model_validate_json(
        isolated(["-m", "app.word.check"], data)
    )
    return isolated(
        ["-m", "app.word.fill"], fill.request(data, order.AS_UPLOADED)
    )


def _cases() -> dict[str, tuple[bytes, bytes]]:
    """Returns uploads paired with expected twips or empty bytes to skip."""
    deleted_mark = '<w:rPr><w:del w:id="1" w:author="EDITOR"/></w:rPr>'
    normal = section("12240", 15840)
    wide = section("15840", 12240, "landscape")
    continuous = wide.replace(
        "<w:sectPr>", '<w:sectPr><w:type w:val="continuous"/>'
    )
    footed = section(
        "12240", 15840, footer='<w:footerReference w:type="default" r:id="r2"/>'
    )
    numbers = "".join(
        (
            _run("P", _BLACK),
            _field("PAGE", "9"),
            _run("OF", _BLACK),
            _field("NUMPAGES", "9"),
        )
    ).replace(_SPACE, "")
    date_field = f'<w:fldSimple w:instr="DATE">{_run("SAVED")}</w:fldSimple>'
    cases = {
        "letter": (fixture(normal), b"12240 15840"),
        "wide": (fixture(wide), b"15840 12240"),
        "narrow": (fixture(section("5760", 11520)), b"5760 11520"),
        "sections": (fixture(wide, split=True), b"15840 12240"),
        "missing": (fixture(""), b"12240 15840"),
        "two": (fixture(normal + wide), b""),
        "ambiguous": (
            fixture(section("12240", 15840, "landscape")),
            b"12240 15840",
        ),
        "continuous": (fixture(continuous, split=True), b"15840 12240"),
        "deleted-break": (
            fixture(deleted_mark + wide, split=True),
            b"15840 12240",
        ),
        "controls": (fixture(normal, _controls()), b"12240 15840"),
        "date": (fixture(normal, _SPACE + date_field), b"12240 15840"),
        "fields": (fixture(normal, _fields()), b"12240 15840"),
        "page": (
            fixture(footed, footer=f"<w:p>{numbers}</w:p>"),
            b"12240 15840",
        ),
        "offer": (offer(), b"12240 15840"),
        "review": (_review(), b"12240 15840"),
    }
    for invalid in ("0", "-1", "NaN", "inf", "31681", "1", "012240", "100mm"):
        cases[invalid] = (fixture(section(invalid, 15840)), b"")
    for label in ("white", "paper"):
        cases[label] = (fixture(normal, paper=label), b"12240 15840")
    return cases


def main() -> None:
    """Pipes only checked synthetic copies with verified dimensions."""
    for label, (upload, expected) in _cases().items():
        document = gallery_copy(upload)
        measured = isolated(["-m", "app.word.sizing"], document)
        print(label, measured or "skip", file=sys.stderr)
        if measured != expected:
            sys.exit(f"unexpected first page size for {label}")
        if measured:
            print(
                label,
                measured.decode(),
                base64.b64encode(document).decode(),
                flush=True,
            )


if __name__ == "__main__":
    main()
