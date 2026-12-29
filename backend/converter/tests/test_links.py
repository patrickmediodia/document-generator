"""Looks at what can be clicked in a PDF of a file that uploads accept."""

import base64
import struct
import zlib

import containers
import documents
import filled
import pdf_reading
import samples
import steps

from app.word.rules import addresses

_R = (
    "xmlns:r="
    '"http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
)
_DRAWING = "http://schemas.openxmlformats.org/drawingml/2006/"
_A = f'xmlns:a="{_DRAWING}main"'
_DSP = 'xmlns:dsp="http://schemas.microsoft.com/office/drawing/2008/diagram"'
_DGM = f'xmlns:dgm="{_DRAWING}diagram"'
_DIAGRAM_DRAWING = (
    "http://schemas.microsoft.com/office/2007/relationships/diagramDrawing"
)
# A link that must arrive, which shows that the reading finds links.
_ALLOWED = "https://example.org/allowed"
_FIELD = "{{name}}"


def _pdf() -> bytes:
    """Builds a one-page PDF with a link of each kind that uploads refuse.

    Returns:
        The file.
    """
    targets = [
        b"/S /URI /URI (javascript:alert\\(1\\))",
        b"/S /URI /URI (file:///etc/passwd)",
        b"/S /JavaScript /JS (app.alert\\(1\\))",
        b"/S /Launch /F (program.exe)",
    ]
    drawn = b"1 0 0 rg 20 80 60 40 re f"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 200] "
        b"/Contents 4 0 R /Annots ["
        + b" ".join(b"%d 0 R" % (5 + i) for i in range(len(targets)))
        + b"] >>",
        b"<< /Length %d >>\nstream\n%s\nendstream" % (len(drawn), drawn),
        *(
            b"<< /Type /Annot /Subtype /Link /Rect [%d 20 %d 60] /A << %s >> >>"
            % (20 + 50 * i, 60 + 50 * i, target)
            for i, target in enumerate(targets)
        ),
    ]
    data = b"%PDF-1.4\n"
    places = []
    for number, content in enumerate(objects, 1):
        places.append(len(data))
        data += b"%d 0 obj\n%s\nendobj\n" % (number, content)
    table = b"".join(b"%010d 00000 n \n" % place for place in places)
    return data + (
        b"xref\n0 %d\n0000000000 65535 f \n%strailer\n"
        b"<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n"
        % (len(objects) + 1, table, len(objects) + 1, len(data))
    )


def _emf(pdf: bytes) -> bytes:
    """Wraps a PDF in an EMF picture, in the comment that Office writes.

    Returns:
        The picture.
    """
    held = pdf + b"\0" * (-len(pdf) % 4)
    described = b"".join(
        (
            struct.pack("<II", 0x43494447, 0x40000004),
            struct.pack("<4i", 0, 0, 299, 199),
            struct.pack("<III", 1, 0x50444620, 1),
            struct.pack("<II", len(pdf), 80),
            held,
        )
    )
    comment = struct.pack("<III", 70, 12 + len(described), len(described))
    end = struct.pack("<IIIII", 14, 20, 0, 0, 20)
    size = 88 + len(comment) + len(described) + len(end)
    header = b"".join(
        (
            struct.pack("<II", 1, 88),
            struct.pack("<4i4i", 0, 0, 299, 199, 0, 0, 10500, 7000),
            struct.pack("<IIII", 0x464D4520, 0x10000, size, 3),
            struct.pack("<HHIII", 1, 0, 0, 0, 0),
            struct.pack("<2i2i", 1920, 1080, 508, 286),
        )
    )
    return header + comment + described + end


def _svg(inside: bytes) -> bytes:
    """Draws an SVG picture that holds another picture in an address.

    Returns:
        The drawing.
    """
    held = base64.b64encode(inside).decode()
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="300" height="200">'
        '<image width="300" height="200" '
        f'href="data:image/png;base64,{held}"/></svg>'
    ).encode()


def _pictured(picture: bytes) -> bytes:
    return samples.document(
        samples.paragraph(_FIELD), samples.picture(1), pictures=[picture]
    )


def _diagram() -> bytes:
    """Builds a diagram as Word holds it, with its drawing.

    Returns:
        The package's bytes.
    """
    shown = (
        '<w:p><w:r><w:drawing><wp:inline xmlns:wp="'
        f'{_DRAWING}wordprocessingDrawing"><wp:extent cx="3600000" '
        'cy="1800000"/><wp:docPr id="1" name="d"/>'
        f'<a:graphic {_A}><a:graphicData uri="{_DRAWING}diagram">'
        f'<dgm:relIds {_DGM} {_R} r:dm="r0" r:lo="r1" r:qs="r2" r:cs="r3"/>'
        "</a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>"
    )
    link = f'<w:p><w:hyperlink {_R} r:id="r5"><w:r><w:t>Web</w:t></w:r>'
    link += "</w:hyperlink></w:p>"
    data = (
        f'<dgm:dataModel {_DGM} {_A}><dgm:ptLst><dgm:pt modelId="1" '
        'type="doc"/></dgm:ptLst><dgm:extLst><a:ext uri="http://schemas.'
        'microsoft.com/office/drawing/2008/diagram">'
        f'<dsp:dataModelExt {_DSP} relId="r4"/></a:ext></dgm:extLst>'
        "</dgm:dataModel>"
    )
    drawing = (
        f"<dsp:drawing {_DSP} {_A}><dsp:spTree><dsp:nvGrpSpPr>"
        '<dsp:cNvPr id="0" name=""/><dsp:cNvGrpSpPr/></dsp:nvGrpSpPr>'
        '<dsp:grpSpPr/><dsp:sp modelId="2"><dsp:nvSpPr><dsp:cNvPr id="0" '
        'name=""/><dsp:cNvSpPr/></dsp:nvSpPr><dsp:spPr><a:xfrm><a:off x="0" '
        'y="0"/><a:ext cx="3000000" cy="1000000"/></a:xfrm><a:prstGeom '
        'prst="rect"/></dsp:spPr><dsp:txBody><a:bodyPr/><a:p><a:r><a:t>'
        "Boxed</a:t></a:r></a:p></dsp:txBody></dsp:sp></dsp:spTree>"
        "</dsp:drawing>"
    )
    parts = {
        "word/diagrams/data.xml": data,
        "word/diagrams/layout.xml": f"<dgm:layoutDef {_DGM}/>",
        "word/diagrams/style.xml": f"<dgm:styleDef {_DGM}/>",
        "word/diagrams/colors.xml": f"<dgm:colorsDef {_DGM}/>",
        "word/diagrams/drawing.xml": drawing,
    }
    return documents.docx(
        documents.paragraph(_FIELD) + shown + link,
        parts=parts,
        links=(
            ("diagramData", "diagrams/data.xml"),
            ("diagramLayout", "diagrams/layout.xml"),
            ("diagramQuickStyle", "diagrams/style.xml"),
            ("diagramColors", "diagrams/colors.xml"),
            (_DIAGRAM_DRAWING, "diagrams/drawing.xml"),
            ("hyperlink", _ALLOWED, "External"),
        ),
    )


def test_reads_links_and_actions_from_plain_and_compressed_objects() -> None:
    """Checks the reader independently of the converter."""
    plain = f"/S /URI /URI ({_ALLOWED})".encode()
    packed = zlib.compress(b"/S/Named /N/NextPage")

    assert pdf_reading.acts(plain + b"\nstream\n" + packed) == {
        "links": [_ALLOWED],
        "actions": ["Named", "URI"],
    }


def test_only_allowed_links_reach_a_pdf() -> None:
    """Checks pictures that hold other files, a chart and a diagram."""
    # The upload checks the outer picture, not the file it embeds.
    accepted = {
        "PDF in an EMF": _pictured(_emf(_pdf())),
        "PDF in a drawing": _pictured(_svg(_pdf())),
        "drawing in a drawing": _pictured(
            _svg(
                b'<svg xmlns="http://www.w3.org/2000/svg">'
                b'<a href="javascript:alert(1)"><text y="20">In</text></a>'
                b"</svg>"
            )
        ),
        "chart": samples.document(
            samples.paragraph(_FIELD),
            samples.chart(),
            chart_data=(["North", "South"], ["3", "5"]),
        ),
        "diagram": _diagram(),
    }
    # Filling also runs the upload check, which every file must pass.
    made = [
        filled.fill(data, {"name:name": "Ann"}, for_pdf=True)
        for data in accepted.values()
    ]

    with containers.Converter(containers.REAL_IMAGE) as converter:
        answers = converter.results(
            [steps.accept(), *map(steps.document, made)],
            seconds=300,
        )[1:]

    for name, answer in zip(accepted, answers, strict=True):
        described = answer.get("described")
        assert isinstance(described, dict), (name, answer)
        assert described["actions"] in ([], ["URI"]), name
        assert all(
            addresses.is_allowed_link(str(link)) for link in described["links"]
        ), (name, described["links"])
        words = " ".join(described["pages"]).split()
        if name == "chart":
            assert "North" in words and "South" in words
        if name == "diagram":
            assert "Boxed" in words
            assert described["links"] == [_ALLOWED]
