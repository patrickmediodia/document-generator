"""Tests that no `{{name}}` of a document is passed over in silence.

Each case puts a few names into unusual combinations of places. Every one of
them must be a field, or be named in a notice.
"""

from collections.abc import Sequence
import itertools

import documents
import hypothesis
from hypothesis import strategies as st

from app.word import check
from app.word import results

_DRAWING = (
    'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/'
    'wordprocessingDrawing" xmlns:v="urn:schemas-microsoft-com:vml" '
    'xmlns:wps="http://schemas.microsoft.com/office/word/2010/'
    'wordprocessingShape"'
)
_HYPERLINK = documents.OFFICE + "hyperlink"
_PACKAGE = "http://schemas.openxmlformats.org/package/2006"
_FOOTNOTES = f"{documents.WORD}footnotes+xml"


@st.composite
def _pieces(draw: st.DrawFn, text: str) -> list[str]:
    """Splits text at any places, as Word splits runs.

    Returns:
        The pieces.
    """
    cuts = draw(st.sets(st.integers(1, len(text) - 1), max_size=4))
    ends = [0, *sorted(cuts), len(text)]
    return [text[start:end] for start, end in itertools.pairwise(ends)]


def _runs(pieces: Sequence[str], element: str = "t") -> str:
    return "".join(
        f'<w:r><w:{element} xml:space="preserve">{piece}</w:{element}></w:r>'
        for piece in pieces
    )


def _mark(kind: str) -> str:
    return f'<w:r><w:fldChar w:fldCharType="{kind}"/></w:r>'


def _complex(code: str) -> str:
    begin, separate, end = map(_mark, ("begin", "separate", "end"))
    result = _runs(["shown"])
    return f"{begin}{code}{separate}{result}{end}"


def _inserted(runs: str) -> str:
    return f'<w:ins w:id="1" w:author="a">{runs}</w:ins>'


@st.composite
def _content(draw: st.DrawFn, name: str) -> str:
    """Builds what one paragraph holds, with the name somewhere in it.

    Returns:
        The XML.
    """
    marker = f"{{{{{name}}}}}"
    kind = draw(
        st.sampled_from(
            ("text", "inserted", "code", "nested", "outer", "simple", "drawing")
        )
    )
    if kind in ("text", "inserted"):
        runs = _runs(draw(_pieces(marker)))
        return _inserted(runs) if kind == "inserted" else runs
    if kind == "drawing":
        attribute, holder = draw(
            st.sampled_from(
                (
                    ("descr", "wp:docPr"),
                    ("title", "wp:docPr"),
                    ("alt", "v:shape"),
                    ("title", "v:shape"),
                )
            )
        )
        return f'<w:r {_DRAWING}><{holder} {attribute}="{marker}"/></w:r>'
    # Word takes no field inside a link's instruction.
    commands = ("IF 1 = 1",) if kind == "outer" else ("IF 1 = 1", "HYPERLINK")
    command = draw(st.sampled_from(commands))
    address = "https://example.com/" if command == "HYPERLINK" else ""
    written = f' {command} "{address}{marker}" '
    if kind == "simple":
        quoted = written.replace('"', "&quot;")
        return f'<w:fldSimple w:instr="{quoted}">{_runs(["x"])}</w:fldSimple>'
    code = _runs(draw(_pieces(written)), "instrText")
    inner = _complex(_runs([" PAGE "], "instrText"))
    if kind == "nested":
        outer = _runs([" IF 1 = 1 "], "instrText")
        return _complex(outer + _complex(code))
    if kind == "outer":
        return _complex(code + inner)
    return _complex(code)


def _text_box(content: str) -> str:
    """Puts content in a text box, which Word saves in two forms.

    Returns:
        The paragraph that anchors it.
    """
    box = f"<w:txbxContent>{content}</w:txbxContent>"
    return (
        f"<w:p><w:r {_DRAWING}><mc:AlternateContent>"
        f'<mc:Choice Requires="wps"><w:drawing><wps:txbx>{box}</wps:txbx>'
        f"</w:drawing></mc:Choice><mc:Fallback><w:pict><v:textbox>{box}"
        "</v:textbox></w:pict></mc:Fallback></mc:AlternateContent></w:r></w:p>"
    )


@st.composite
def _block(draw: st.DrawFn, name: str) -> str:
    """Builds a paragraph with the name, perhaps inside other things.

    Returns:
        The XML.
    """
    block = f"<w:p>{draw(_content(name))}</w:p>"
    wrappers = st.sampled_from(
        ("box", "table", "group", "locked", "settingless", "google", "two")
    )
    for wrapper in draw(st.lists(wrappers, max_size=2)):
        if wrapper == "box":
            block = _text_box(block)
        elif wrapper == "table":
            block = f"<w:tbl><w:tr><w:tc>{block}</w:tc></w:tr></w:tbl>"
        elif wrapper == "group":
            block = documents.control("<w:group/>", block, tag="group")
        elif wrapper == "locked":
            block = documents.control(content=block, lock="contentLocked")
        elif wrapper == "google":
            block = documents.control(content=block, tag="goog_rdk_1")
        elif wrapper == "two":
            block = documents.control(content=block + "<w:p/>", tag="rich")
        else:
            block = f"<w:sdt><w:sdtContent>{block}</w:sdtContent></w:sdt>"
    return block


@st.composite
def _document(draw: st.DrawFn) -> tuple[list[str], bytes]:
    """Builds a document with some names, each in a place of its own.

    Returns:
        The names and the file.
    """
    names = [f"name_{number}" for number in range(draw(st.integers(1, 5)))]
    body = documents.paragraph("{{client}}")
    header = footnotes = comments = properties = ""
    links: list[tuple[str, str] | tuple[str, str, str]] = []
    for name in names:
        place = draw(
            st.sampled_from(
                ("body", "header", "footnote", "comment", "link", "property")
            )
        )
        if place == "body":
            body += draw(_block(name))
        elif place == "header":
            header += draw(_block(name))
        elif place == "footnote":
            footnotes += draw(_block(name))
        elif place == "comment":
            comments += draw(_block(name))
        elif place == "link":
            brace = draw(st.sampled_from(("{{", "%7B%7B")))
            address = f"https://example.com/{brace}{name}}}}}"
            links.append((_HYPERLINK, address, "External"))
        else:
            properties += f"{{{{{name}}}}} "
    core = (
        '<cp:coreProperties xmlns:dc="http://purl.org/dc/elements/1.1/" '
        f'xmlns:cp="{_PACKAGE}/metadata/core-properties">'
        f"<dc:title>{properties}</dc:title></cp:coreProperties>"
    )
    footnote = f'<w:footnote w:id="1">{footnotes or "<w:p/>"}</w:footnote>'
    comment = f'<w:comment w:id="1">{comments or "<w:p/>"}</w:comment>'
    content = documents.docx(
        body,
        parts={
            "word/header1.xml": documents.part("hdr", header or "<w:p/>"),
            "word/footnotes.xml": documents.part("footnotes", footnote),
            "word/comments.xml": documents.part("comments", comment),
            "docProps/core.xml": core,
        },
        links=(
            ("header", "header1.xml"),
            ("footnotes", "footnotes.xml"),
            ("comments", "comments.xml"),
            *links,
        ),
        types={"word/footnotes.xml": _FOOTNOTES},
    )
    return names, content


@hypothesis.settings(
    max_examples=500,
    derandomize=True,
    deadline=None,
    suppress_health_check=[hypothesis.HealthCheck.too_slow],
)
@hypothesis.given(_document())
def test_every_name_is_a_field_or_in_a_notice(
    document: tuple[list[str], bytes],
) -> None:
    """Checks that each name is accounted for."""
    names, content = document

    scan = check.examine(content)

    assert isinstance(scan, results.Accepted), scan
    fields = {field.root.id for field in scan.fields}
    said = " ".join(notice.message for notice in scan.notices)
    silent = [
        name
        for name in names
        if "name:" + name.replace("_", " ") not in fields
        and f"\u201c{name}\u201d" not in said
    ]
    assert not silent
