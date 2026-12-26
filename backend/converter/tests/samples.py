"""Builds invented Word documents and pictures in code."""

from collections.abc import Sequence
import io
import random
import struct
from xml.sax import saxutils
import zipfile
import zlib

_WORD = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_LINKS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_PACKAGE = "http://schemas.openxmlformats.org/package/2006/relationships"
_TYPES = "http://schemas.openxmlformats.org/package/2006/content-types"
_DRAWING = "http://schemas.openxmlformats.org/drawingml/2006/"
_MATH = "http://schemas.openxmlformats.org/officeDocument/2006/math"
_CHART_TYPE = (
    "application/vnd.openxmlformats-officedocument.drawingml.chart+xml"
)
_MAIN_TYPE = (
    "application/vnd.openxmlformats-officedocument"
    ".wordprocessingml.document.main+xml"
)
# English Metric Units in a centimetre.
_CENTIMETRE = 360_000


def paragraph(text: str, font: str = "", *, new_page: bool = False) -> str:
    """Writes one paragraph, in one font.

    Returns:
        Its markup.
    """
    fonts = "".join(
        f' w:{kind}="{font}"' for kind in ("ascii", "hAnsi", "cs", "eastAsia")
    )
    run = f"<w:rPr><w:rFonts{fonts}/></w:rPr>" if font else ""
    page = "<w:pPr><w:pageBreakBefore/></w:pPr>" if new_page else ""
    return (
        f'<w:p>{page}<w:r>{run}<w:t xml:space="preserve">'
        f"{saxutils.escape(text)}</w:t></w:r></w:p>"
    )


def table(rows: Sequence[Sequence[str]]) -> str:
    """Writes a table with one paragraph in each cell.

    Returns:
        Its markup.
    """
    width = '<w:tcPr><w:tcW w:w="3000" w:type="dxa"/></w:tcPr>'
    body = "".join(
        "<w:tr>"
        + "".join(f"<w:tc>{width}{paragraph(cell)}</w:tc>" for cell in row)
        + "</w:tr>"
        for row in rows
    )
    columns = '<w:gridCol w:w="3000"/>' * len(rows[0])
    return f"<w:tbl><w:tblPr/><w:tblGrid>{columns}</w:tblGrid>{body}</w:tbl>"


def picture(number: int, centimetres: int = 5) -> str:
    """Writes a paragraph that shows the document's picture of that number.

    Returns:
        Its markup.
    """
    side = centimetres * _CENTIMETRE
    size = f'cx="{side}" cy="{side}"'
    return (
        "<w:p><w:r><w:drawing><wp:inline>"
        f'<wp:extent {size}/><wp:docPr id="{number}" name="p{number}"/>'
        f'<a:graphic><a:graphicData uri="{_DRAWING}picture"><pic:pic>'
        f'<pic:nvPicPr><pic:cNvPr id="{number}" name="p{number}"/>'
        "<pic:cNvPicPr/></pic:nvPicPr><pic:blipFill>"
        f'<a:blip r:embed="p{number}"/><a:stretch><a:fillRect/></a:stretch>'
        '</pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/>'
        f'<a:ext {size}/></a:xfrm><a:prstGeom prst="rect"/></pic:spPr>'
        "</pic:pic></a:graphicData></a:graphic></wp:inline>"
        "</w:drawing></w:r></w:p>"
    )


def _math_run(text: str) -> str:
    return f"<m:r><m:t>{saxutils.escape(text)}</m:t></m:r>"


def equation(left: str, top: str, bottom: str) -> str:
    """Writes a paragraph of its own with an equation that has a fraction.

    Returns:
        Its markup.
    """
    fraction = (
        f"<m:f><m:num>{_math_run(top)}</m:num>"
        f"<m:den>{_math_run(bottom)}</m:den></m:f>"
    )
    return (
        f"<w:p><m:oMathPara><m:oMath>{_math_run(left)}{fraction}"
        "</m:oMath></m:oMathPara></w:p>"
    )


def sentence(before: str, formula: str, after: str) -> str:
    """Writes a paragraph with an equation between its words.

    Returns:
        Its markup.
    """
    words = [
        f'<w:r><w:t xml:space="preserve">{saxutils.escape(text)}</w:t></w:r>'
        for text in (before, after)
    ]
    math = f"<m:oMath>{_math_run(formula)}</m:oMath>"
    return f"<w:p>{words[0]}{math}{words[1]}</w:p>"


def chart() -> str:
    """Writes a paragraph that shows the document's chart.

    Returns:
        Its markup.
    """
    size = f'cx="{10 * _CENTIMETRE}" cy="{7 * _CENTIMETRE}"'
    return (
        "<w:p><w:r><w:drawing><wp:inline>"
        f'<wp:extent {size}/><wp:docPr id="99" name="chart"/>'
        f'<a:graphic><a:graphicData uri="{_DRAWING}chart">'
        f'<c:chart xmlns:c="{_DRAWING}chart" r:id="chart"/>'
        "</a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>"
    )


def _cache(kind: str, cells: str, values: Sequence[str]) -> str:
    """Writes data as Word does: the workbook's cells, and a copy of them.

    Returns:
        Its markup.
    """
    points = "".join(
        f'<c:pt idx="{number}"><c:v>{value}</c:v></c:pt>'
        for number, value in enumerate(values)
    )
    return (
        f"<c:{kind}Ref><c:f>Sheet1!{cells}</c:f><c:{kind}Cache>"
        f'<c:ptCount val="{len(values)}"/>{points}'
        f"</c:{kind}Cache></c:{kind}Ref>"
    )


def _axis(kind: str, number: int, other: int, place: str) -> str:
    return (
        f'<c:{kind}><c:axId val="{number}"/><c:scaling>'
        '<c:orientation val="minMax"/></c:scaling><c:delete val="0"/>'
        f'<c:axPos val="{place}"/><c:tickLblPos val="nextTo"/>'
        f'<c:crossAx val="{other}"/></c:{kind}>'
    )


def _column_chart(categories: Sequence[str], values: Sequence[str]) -> str:
    """Writes a column chart of one series, as Word holds it.

    Returns:
        The chart's part.
    """
    series = (
        '<c:ser><c:idx val="0"/><c:order val="0"/><c:tx>'
        + _cache("str", "$B$1", ["Sales"])
        + "</c:tx><c:cat>"
        + _cache("str", "$A$2:$A$3", categories)
        + "</c:cat><c:val>"
        + _cache("num", "$B$2:$B$3", values)
        + "</c:val></c:ser>"
    )
    return (
        f'<c:chartSpace xmlns:c="{_DRAWING}chart" xmlns:a="{_DRAWING}main">'
        '<c:chart><c:autoTitleDeleted val="1"/><c:plotArea><c:layout/>'
        '<c:barChart><c:barDir val="col"/><c:grouping val="clustered"/>'
        f'{series}<c:axId val="1"/><c:axId val="2"/></c:barChart>'
        + _axis("catAx", 1, 2, "b")
        + _axis("valAx", 2, 1, "l")
        + "</c:plotArea></c:chart></c:chartSpace>"
    )


def _relationships(entries: Sequence[tuple[str, str, str]]) -> str:
    body = "".join(
        f'<Relationship Id="{name}" Type="{_LINKS}/{kind}" Target="{target}"/>'
        for name, kind, target in entries
    )
    return f'<Relationships xmlns="{_PACKAGE}">{body}</Relationships>'


def document(
    *blocks: str,
    pictures: Sequence[bytes] = (),
    chart_data: tuple[Sequence[str], Sequence[str]] | None = None,
) -> bytes:
    """Packs paragraphs, tables, pictures and a chart into a `.docx` file.

    Args:
        blocks: The markup of the body, in order.
        pictures: The PNG file of each picture.
        chart_data: The names and values of the chart's columns.

    Returns:
        The file.
    """
    namespaces = (
        f'xmlns:w="{_WORD}" xmlns:r="{_LINKS}" '
        f'xmlns:wp="{_DRAWING}wordprocessingDrawing" '
        f'xmlns:a="{_DRAWING}main" xmlns:pic="{_DRAWING}picture" '
        f'xmlns:m="{_MATH}"'
    )
    types = (
        f'<Types xmlns="{_TYPES}">'
        '<Default Extension="rels" ContentType='
        '"application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="png" ContentType="image/png"/>'
        '<Override PartName="/word/document.xml" '
        f'ContentType="{_MAIN_TYPE}"/>'
        '<Override PartName="/word/charts/chart1.xml" '
        f'ContentType="{_CHART_TYPE}"/></Types>'
    )
    main = ("main", "officeDocument", "word/document.xml")
    shown = [
        (f"p{number}", "image", f"media/{number}.png")
        for number in range(1, len(pictures) + 1)
    ]
    if chart_data:
        shown.append(("chart", "chart", "charts/chart1.xml"))
    body = "".join(blocks)
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w", zipfile.ZIP_DEFLATED) as package:
        package.writestr("[Content_Types].xml", types)
        package.writestr("_rels/.rels", _relationships([main]))
        package.writestr("word/_rels/document.xml.rels", _relationships(shown))
        package.writestr(
            "word/document.xml",
            f"<w:document {namespaces}><w:body>{body}</w:body></w:document>",
        )
        if chart_data:
            package.writestr(
                "word/charts/chart1.xml", _column_chart(*chart_data)
            )
        for number, data in enumerate(pictures, start=1):
            package.writestr(f"word/media/{number}.png", data)
    return packed.getvalue()


def _chunk(kind: bytes, data: bytes) -> bytes:
    check = struct.pack(">I", zlib.crc32(kind + data))
    return struct.pack(">I", len(data)) + kind + data + check


def png(width: int, height: int, *, noisy: bool = False) -> bytes:
    """Draws a picture: flat, or noise that does not compress.

    Returns:
        The PNG file.
    """
    noise = random.Random(width)
    packer = zlib.compressobj(1)
    flat = b"\x00" + b"\x40\x80\xc0" * width
    rows = [
        packer.compress(b"\x00" + noise.randbytes(width * 3) if noisy else flat)
        for _ in range(height)
    ]
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", header)
        + _chunk(b"IDAT", b"".join(rows) + packer.flush())
        + _chunk(b"IEND", b"")
    )
