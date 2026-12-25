"""Tests that notices say exactly what filling leaves in a document.

Each case puts a few names into unusual combinations of places, also inside
controls in controls. The document is then filled with changed answers, and a
name must be in a notice exactly if the filled copy still holds it.
"""

from collections.abc import Sequence
import itertools
import urllib.parse

import documents
import filled
import hypothesis
from hypothesis import strategies as st
from lxml import etree

from app import api_models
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
_OFFICE_NS = documents.OFFICE.rstrip("/")
_RELATIONSHIPS = f'xmlns:r="{_OFFICE_NS}"'
_ID = f"{{{_OFFICE_NS}}}id"
_CONDITIONAL = "inside a field were left"
# The kinds of content that show the name as text of the document.
_TYPED = ("text", "inserted")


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
def _content(draw: st.DrawFn, name: str, kinds: Sequence[str]) -> str:
    """Builds what one paragraph holds, with the name somewhere in it.

    Args:
        draw: Draws the parts.
        name: The name.
        kinds: The kinds of content to choose from.

    Returns:
        The XML, where `LINK` stands for a link's relationship ID.
    """
    marker = f"{{{{{name}}}}}"
    kind = draw(st.sampled_from(kinds))
    if kind in _TYPED:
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
    if kind == "link":
        return (
            f'<w:hyperlink {_RELATIONSHIPS} r:id="LINK">{_runs(["to"])}'
            "</w:hyperlink>"
        )
    if kind == "merge":
        written = _runs(draw(_pieces(f' MERGEFIELD "{name}" ')), "instrText")
        return _complex(written)
    if kind == "form":
        data = f'<w:ffData><w:name w:val="{name}"/></w:ffData>'
        begin = (
            f'<w:r><w:fldChar w:fldCharType="begin">{data}</w:fldChar></w:r>'
        )
        code = _runs([" FORMTEXT "], "instrText")
        separate, end = _mark("separate"), _mark("end")
        return f"{begin}{code}{separate}{end}"
    return draw(_instruction(marker, kind))


@st.composite
def _instruction(draw: st.DrawFn, marker: str, kind: str) -> str:
    """Builds a field with the marker in its instruction.

    Returns:
        The XML.
    """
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


_KINDS = (
    *_TYPED,
    "code",
    "nested",
    "outer",
    "simple",
    "drawing",
    "link",
    "merge",
    "form",
)
# A comment has no fields to fill, and its links and form fields are its text.
_COMMENT_KINDS = (*_TYPED, "code", "nested", "outer", "simple", "drawing")
_WRAPPERS = (
    "box",
    "table",
    "group",
    "locked",
    "settingless",
    "google",
    "two",
    "text",
    "rich",
)


def _wrapped(block: str, wrapper: str, tag: str) -> str:
    """Puts a block inside something.

    Returns:
        The XML.
    """
    around = {
        "box": _text_box(block),
        "table": f"<w:tbl><w:tr><w:tc>{block}</w:tc></w:tr></w:tbl>",
        "settingless": f"<w:sdt><w:sdtContent>{block}</w:sdtContent></w:sdt>",
        "group": documents.control("<w:group/>", block, tag=tag),
        "locked": documents.control(content=block, lock="contentLocked"),
        "google": documents.control(content=block, tag="goog_rdk_1"),
        "two": documents.control(content=block + "<w:p/>", tag=tag),
        "text": documents.control(documents.TEXT, block, tag=tag),
        "rich": documents.control(content=block, tag=tag),
    }
    return around[wrapper]


@st.composite
def _block(draw: st.DrawFn, name: str, kinds: Sequence[str]) -> str:
    """Builds a paragraph with the name, perhaps inside other things.

    Returns:
        The XML.
    """
    block = f"<w:p>{draw(_content(name, kinds))}</w:p>"
    wrappers = draw(st.lists(st.sampled_from(_WRAPPERS), max_size=3))
    for depth, wrapper in enumerate(wrappers):
        block = _wrapped(block, wrapper, f"{wrapper} {name[-1]} {depth}")
    return block


@st.composite
def _document(draw: st.DrawFn) -> tuple[list[str], bytes]:
    """Builds a document with some names, each in a place of its own.

    Returns:
        The names and the file.
    """
    names = [f"name_{number}" for number in range(draw(st.integers(1, 5)))]
    stories = {
        "document": documents.paragraph("{{client}}"),
        "header1": "",
        "footnotes": "",
    }
    links: dict[str, list[tuple[str, str] | tuple[str, str, str]]] = {
        story: [] for story in stories
    }
    links["document"] = [
        ("header", "header1.xml"),
        ("footnotes", "footnotes.xml"),
        ("comments", "comments.xml"),
    ]
    comments = properties = ""
    for name in names:
        place = draw(st.sampled_from((*stories, "comment", "property")))
        if place == "comment":
            comments += draw(_block(name, _COMMENT_KINDS))
        elif place == "property":
            properties += f"{{{{{name}}}}} "
        else:
            block = draw(_block(name, _KINDS))
            brace = draw(st.sampled_from(("{{", "%7B%7B")))
            if 'r:id="LINK"' in block:
                block = block.replace('"LINK"', f'"r{len(links[place])}"')
                address = f"https://example.com/{brace}{name}}}}}"
                links[place].append((_HYPERLINK, address, "External"))
            stories[place] += block
    core = (
        '<cp:coreProperties xmlns:dc="http://purl.org/dc/elements/1.1/" '
        f'xmlns:cp="{_PACKAGE}/metadata/core-properties">'
        f"<dc:title>{properties}</dc:title></cp:coreProperties>"
    )
    footnote = stories["footnotes"] or "<w:p/>"
    comment = comments or "<w:p/>"
    parts = {
        "word/header1.xml": documents.part(
            "hdr", stories["header1"] or "<w:p/>"
        ),
        "word/footnotes.xml": documents.part(
            "footnotes", f'<w:footnote w:id="1">{footnote}</w:footnote>'
        ),
        "word/comments.xml": documents.part(
            "comments", f'<w:comment w:id="1">{comment}</w:comment>'
        ),
        "docProps/core.xml": core,
    }
    for story, found in links.items():
        rels = documents.relationships(*found)
        parts[f"word/_rels/{story}.xml.rels"] = rels
    content = documents.docx(
        stories["document"],
        parts=parts,
        types={"word/footnotes.xml": _FOOTNOTES},
    )
    return names, content


def _used_links(entries: dict[str, bytes], name: str) -> list[str]:
    """Reads the targets of the links that a part still uses.

    Returns:
        The targets, decoded.
    """
    source = name.replace("_rels/", "").removesuffix(".rels")
    used = {node.get(_ID) for node in etree.fromstring(entries[source]).iter()}
    return [
        urllib.parse.unquote(node.get("Target", ""))
        for node in etree.fromstring(entries[name])
        if node.get("TargetMode") == "External" and node.get("Id") in used
    ]


def _held(content: bytes) -> str:
    """Reads everything that a document holds.

    Returns:
        The text and attributes of every part, and the links that are used.
    """
    entries = filled.entries(content)
    pieces: list[str] = []
    for name, data in entries.items():
        if name.startswith("word/_rels/"):
            pieces += _used_links(entries, name)
        elif name.startswith(("word/", "docProps/")):
            root = etree.fromstring(data)
            pieces.append("".join(map(str, root.itertext())))
            pieces += [str(v) for node in root.iter() for v in node.values()]
    return " ".join(pieces)


def _answers(scan: results.Accepted, *, keep: bool) -> dict[str, str | bool]:
    """Answers every text field, with its own text or with other text.

    Returns:
        The answers.
    """
    return {
        field.root.id: field.root.start if keep else "changed"
        for field in scan.fields
        if isinstance(field.root, api_models.TextField)
    }


@hypothesis.settings(
    max_examples=1_000,
    derandomize=True,
    deadline=None,
    suppress_health_check=[hypothesis.HealthCheck.too_slow],
)
@hypothesis.given(_document())
def test_notices_say_what_filling_leaves(
    document: tuple[list[str], bytes],
) -> None:
    """Checks each name against a copy filled with changed answers."""
    names, content = document

    scan = check.examine(content)

    assert isinstance(scan, results.Accepted), scan
    changed = _held(filled.fill(content, _answers(scan, keep=False)))
    kept = _held(filled.fill(content, _answers(scan, keep=True)))
    plain, conditional = (
        " ".join(
            notice.message
            for notice in scan.notices
            if (_CONDITIONAL in notice.message) is which
        )
        for which in (False, True)
    )
    for name in names:
        quoted = f"\u201c{name}\u201d"
        assert (quoted in plain) == (name in changed), name
        # What stays only with a field's own text has a notice that says so.
        only_kept = name in kept and name not in changed
        assert (quoted in conditional and quoted not in plain) == only_kept
