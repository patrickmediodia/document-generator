"""Exercises the isolated check and blank fill before measuring page one."""

import base64
import io
import subprocess
import sys
import zipfile

from app.word import fill, results, sample
from app.word.filling import prepare


def section(width: str, height: int, orientation: str = "portrait") -> str:
    """Returns a Word section in twips."""
    return (
        f'<w:sectPr><w:pgSz w:w="{width}" w:h="{height}" w:orient="{orientation}"/>'
        '<w:pgMar w:top="720" w:left="720" w:right="720" w:bottom="720"/>'
        "</w:sectPr>"
    )


def fixture(
    layout: str, extra: str = "", split: bool = False, colored: bool = False
) -> bytes:
    """Returns a two-page upload with static text and conspicuous saved fields."""
    first = (
        '<w:pPr><w:spacing w:before="6000"/>'
        + (layout if split else "")
        + "</w:pPr>"
    )
    background = '<w:background w:color="FFF2CC"/>' if colored else ""
    final = section("12240", 15840) if split else layout
    page = "" if split else '<w:r><w:br w:type="page"/></w:r>'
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
                b'<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                b'<Override PartName="/word/settings.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.settings+xml"/></Types>',
            ),
        )
        doc.writestr(
            "word/_rels/document.xml.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="r1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/settings" Target="settings.xml"/></Relationships>',
        )
        doc.writestr(
            "word/settings.xml",
            '<w:settings xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:displayBackgroundShape/></w:settings>',
        )
        doc.writestr(
            "word/document.xml",
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            f"{background}<w:body><w:p>"
            '<w:r><w:rPr><w:color w:val="FF0000"/><w:sz w:val="48"/></w:rPr><w:t>FIRST</w:t></w:r>'
            "<w:r><w:t>{{placeholder}}</w:t></w:r>"
            '<w:sdt><w:sdtPr><w:tag w:val="client"/><w:text/></w:sdtPr>'
            '<w:sdtContent><w:r><w:rPr><w:color w:val="0000FF"/></w:rPr>'
            "<w:t>PRIVATE</w:t></w:r></w:sdtContent></w:sdt>"
            f'{extra}</w:p><w:p>{first}<w:r><w:rPr><w:color w:val="008000"/>'
            '<w:sz w:val="40"/></w:rPr><w:t>STATIC</w:t></w:r>'
            f'{page}</w:p><w:p><w:r><w:rPr><w:color w:val="0000FF"/>'
            '<w:sz w:val="48"/></w:rPr><w:t>LAST</w:t></w:r></w:p>'
            f"{final}</w:body></w:document>",
        )
    return stream.getvalue()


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
    assert any(getattr(f.root, "start", None) == "PRIVATE" for f in scan.fields)
    order = prepare.make(scan, {}, for_pdf=True)
    assert list(order.values.values()) == ["", ""]
    return isolated(["-m", "app.word.fill"], fill.request(data, order))


def main() -> None:
    """Pipes only checked synthetic blanks with verified dimensions."""
    normal = section("12240", 15840)
    wide = section("15840", 12240, "landscape")
    cases = {
        "letter": (fixture(normal), b"12240 15840"),
        "wide": (fixture(wide), b"15840 12240"),
        "narrow": (fixture(section("5760", 11520)), b"5760 11520"),
        "sections": (fixture(wide, split=True), b"15840 12240"),
        "missing": (fixture(""), b""),
        "two": (fixture(normal + wide), b""),
        "ambiguous": (fixture(section("12240", 15840, "landscape")), b""),
        "continuous": (
            fixture(
                wide.replace(
                    "<w:sectPr>", '<w:sectPr><w:type w:val="continuous"/>'
                ),
                split=True,
            ),
            b"",
        ),
        "date": (
            fixture(
                normal,
                '<w:fldSimple w:instr="DATE"><w:r><w:t>SAVED</w:t></w:r></w:fldSimple>',
            ),
            b"",
        ),
        "page": (
            fixture(
                normal,
                '<w:r><w:fldChar w:fldCharType="begin"/><w:instrText>PAGE</w:instrText><w:fldChar w:fldCharType="separate"/><w:t>SAVED</w:t><w:fldChar w:fldCharType="end"/></w:r>',
            ),
            b"",
        ),
    }
    for invalid in ("0", "-1", "NaN", "inf", "31681", "1", "012240", "100mm"):
        cases[invalid] = (fixture(section(invalid, 15840)), b"")
    cases["paper"] = (fixture(normal, colored=True), b"")
    for label, (upload, expected) in cases.items():
        document = blank(upload)
        measured = isolated(["-c", sys.argv[1]], document)
        print(label, measured or "skip", file=sys.stderr)
        assert measured == expected, label
        if label == "paper":
            # Only the sealed diagnostic compares this rejected case.
            print("paper", 12240, 15840, base64.b64encode(document).decode())
        if measured:
            print(
                "safe",
                measured.decode(),
                base64.b64encode(document).decode(),
                flush=True,
            )


if __name__ == "__main__":
    main()
