"""Tests the field rules on generated structures.

Each generator knows from how it built a part what the answer must be.
`derandomize` fixes the seed, so every run draws the same examples.
"""

from collections.abc import Callable
import contextlib
import dataclasses
import itertools

import hypothesis
from hypothesis import strategies as st
from lxml import etree

from app import errors
from app.word.rules import field_codes

_NAMESPACES = (
    'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
    'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
    'xmlns:x="urn:x" mc:Ignorable="x"'
)
_SETTINGS = hypothesis.settings(
    max_examples=200,
    derandomize=True,
    deadline=None,
    suppress_health_check=[hypothesis.HealthCheck.too_slow],
)


def _refused(body: str) -> bool:
    root = etree.fromstring(
        f"<w:document {_NAMESPACES}><w:body>{body}</w:body></w:document>"
    )
    try:
        field_codes.check(root)
    except errors.RefusedError:
        return True
    return False


# Renders XML, given whether it stands in a deletion.
type _Node = Callable[[bool], str]
type _Wrapper = Callable[[_Node], _Node]


def _text(text: str, stray: str = "") -> _Node:
    mark = f' w:fldCharType="{stray}"' if stray else ""

    def render(deleted: bool) -> str:
        element = "w:delInstrText" if deleted else "w:instrText"
        return f"<w:r><{element}{mark}>{text}</{element}></w:r>"

    return render


def _raw(xml: str) -> _Node:
    return lambda _: xml


def _join(*nodes: _Node) -> _Node:
    return lambda deleted: "".join(node(deleted) for node in nodes)


def _inside(tag: str) -> _Wrapper:
    def wrap(node: _Node) -> _Node:
        return lambda deleted: f"<{tag}>{node(deleted)}</{tag.split()[0]}>"

    return wrap


def _deletion(node: _Node) -> _Node:
    return lambda _: f"<w:del>{node(True)}</w:del>"


def _branch(chosen: str, other: _Node) -> _Wrapper:
    def wrap(node: _Node) -> _Node:
        first, second = (node, other) if chosen == "Choice" else (other, node)
        return lambda deleted: (
            f'<mc:AlternateContent><mc:Choice Requires="x">{first(deleted)}'
            f"</mc:Choice><mc:Fallback>{second(deleted)}</mc:Fallback>"
            "</mc:AlternateContent>"
        )

    return wrap


def _mark(kind: str) -> _Node:
    return _raw(f'<w:r><w:fldChar w:fldCharType="{kind}"/></w:r>')


def _field(*code: _Node) -> _Node:
    return _join(_mark("begin"), *code, _mark("end"))


def _page_code(deleted: bool) -> str:
    return _text(" PAGE ")(deleted)


def _nothing(unused_deleted: bool) -> str:
    return ""


# Content that would change how a field reads, if it counted.
_DECOYS = st.sampled_from(
    [
        _page_code,
        _text(" QUOTE "),
        _mark("end"),
        _mark("begin"),
        _join(_page_code, _mark("end")),
        _field(_page_code),
        _join(_mark("begin"), _page_code),
    ]
)
_CHANGES = [_inside("w:ins"), _inside("w:moveTo"), _deletion]
_BRANCHES = st.builds(
    _branch, st.sampled_from(["Choice", "Fallback"]), st.just(_nothing)
)
# Ways in which some version of the text leaves the content out.
_REMOVABLE = st.one_of(
    st.sampled_from([*_CHANGES, _inside("w:moveFrom"), _inside("x:a")]),
    _BRANCHES,
    st.builds(_branch, st.just("Choice"), _DECOYS),
)
_ANY_WRAPPER = st.one_of(
    _REMOVABLE,
    st.sampled_from(
        [_inside("w:r"), _inside("w:pPr"), _inside('w:fldSimple w:instr="="')]
    ),
)


def _wrapped(node: _Node, wrappers: list[_Wrapper]) -> _Node:
    for wrapper in wrappers:
        node = wrapper(node)
    return node


@st.composite
def _decoy(draw: st.DrawFn) -> _Node:
    wrappers = [draw(_REMOVABLE), *draw(st.lists(_ANY_WRAPPER, max_size=2))]
    return _wrapped(draw(_DECOYS), draw(st.permutations(wrappers)))


@st.composite
def _shown_part(draw: st.DrawFn, text: str) -> _Node:
    """Wraps a part of a code so that some version of the text still has it.

    Returns:
        The wrapped part.
    """
    stray = draw(st.sampled_from(["", "", "begin", "end", "separate"]))
    shown = st.one_of(
        st.sampled_from(_CHANGES),
        _BRANCHES,
        st.builds(_branch, st.just("Fallback"), _DECOYS),
    )
    return _wrapped(_text(text, stray), draw(st.lists(shown, max_size=2)))


_FORBIDDEN = st.sampled_from(
    [
        " INCLUDEPICTURE https://example.invalid/a ",
        " DDEAUTO a b ",
        " HYPERLINK file:///a.invalid ",
    ]
)


@st.composite
def _containers(draw: st.DrawFn, content: str) -> str:
    paragraph = f"<w:p>{content}</w:p>"
    around = draw(
        st.sampled_from(
            [
                "{}",
                "<w:tbl><w:tr><w:tc>{}</w:tc></w:tr></w:tbl>",
                "<w:sdt><w:sdtContent>{}</w:sdtContent></w:sdt>",
                (
                    "<w:p><w:r><w:pict><x:b><w:txbxContent>{}</w:txbxContent>"
                    "</x:b></w:pict></w:r></w:p>"
                ),
                "<w:ins>{}</w:ins>",
            ]
        )
    )
    return around.format(paragraph)


@st.composite
def _forbidden_somewhere(draw: st.DrawFn) -> str:
    code = draw(_FORBIDDEN)
    cuts = sorted(draw(st.lists(st.integers(1, len(code) - 1), max_size=2)))
    ends = [0, *cuts, len(code)]
    nodes: list[_Node] = []
    for start, end in itertools.pairwise(ends):
        nodes.extend(draw(st.lists(_decoy(), max_size=2)))
        nodes.append(draw(_shown_part(code[start:end])))
    nodes.extend(draw(st.lists(_decoy(), max_size=1)))
    return draw(_containers(_field(*nodes)(False)))


@dataclasses.dataclass
class _Words:
    """Listed codes and their switches, as Word writes them."""

    name: str
    switch: str


_LISTED = st.sampled_from(
    [
        _Words(" PAGE ", "\\* Arabic "),
        _Words(" MERGEFIELD a ", "\\* Upper "),
        _Words(" DATE ", '\\@ "yyyy" '),
        _Words(" REF a ", "\\h "),
    ]
)


@st.composite
def _allowed_field(draw: st.DrawFn, depth: int = 2) -> _Node:
    """A field of listed codes, with tracked edits that Word could record.

    Returns:
        The field.
    """
    words = draw(_LISTED)
    name = _text(words.name)
    holds_field = depth > 0 and draw(st.booleans())
    # Replacing the name of a field that holds another one is refused: one
    # choice of the changes would leave the inner field to name it.
    if not holds_field and draw(st.booleans()):
        other = _text(draw(_LISTED).name)
        name = _join(_deletion(other), _inside("w:ins")(name))
    switch = draw(
        st.sampled_from(
            [
                _nothing,
                _text(words.switch),
                _inside("w:ins")(_text(words.switch)),
                _deletion(_text(words.switch)),
            ]
        )
    )
    # A field can go on in the next paragraph.
    paragraph_end = draw(st.sampled_from([_nothing, _raw("</w:p><w:p>")]))
    code = [name, paragraph_end, switch]
    result: list[_Node] = [_raw("<w:r><w:t>1</w:t></w:r>")]
    if holds_field:
        code.append(draw(_allowed_field(depth - 1)))
    if depth and draw(st.booleans()):
        inner = draw(_allowed_field(depth - 1))(False)
        box = f"<w:txbxContent><w:p>{inner}</w:p></w:txbxContent>"
        both = _branch("Choice", _raw(f"<w:pict>{box}</w:pict>"))
        result.append(
            _inside("w:r")(both(_raw(f"<w:drawing>{box}</w:drawing>")))
        )
    field = _field(*code, _mark("separate"), *result)
    change = draw(st.sampled_from([None, _inside("w:ins"), _deletion]))
    # A change cannot wrap the end of a paragraph from inside it.
    split = "</w:p><w:p>" in field(False)
    return field if change is None or depth < 2 or split else change(field)


@st.composite
def _allowed(draw: st.DrawFn) -> str:
    fields = draw(st.lists(_allowed_field(), min_size=1, max_size=3))
    return draw(_containers(_join(*fields)(False)))


_TAGS = [
    "w:p",
    "w:r",
    "w:ins",
    "w:del",
    "w:moveTo",
    "w:tr",
    "w:trPr",
    "w:tc",
    "w:tcPr",
    "w:cellIns",
    "w:txbxContent",
    "w:fldSimple",
    "w:fldChar",
    "w:instrText",
    "w:delInstrText",
    "w:t",
    "mc:AlternateContent",
    "mc:Choice",
    "mc:Fallback",
    "x:a",
]


@st.composite
def _element(draw: st.DrawFn, children: st.SearchStrategy[str]) -> str:
    tag = draw(st.sampled_from(_TAGS))
    mark = draw(st.sampled_from(["", "begin", "separate", "end", "other"]))
    code = draw(st.sampled_from(["", " PAGE ", " DDE ", '"', "\\", "="]))
    attributes = f' w:fldCharType="{mark}"' if mark else ""
    if tag == "w:fldSimple" and code != '"':
        attributes += f' w:instr="{code}"'
    content = "".join(draw(st.lists(children, max_size=4)))
    return f"<{tag}{attributes}>{code}{content}</{tag}>"


_ANYTHING = st.recursive(_element(st.just("")), _element, max_leaves=15)


@_SETTINGS
@hypothesis.given(_forbidden_somewhere())
def test_refuses_a_forbidden_code_in_any_version(body: str) -> None:
    """Checks that no structure hides a code that some version shows."""
    assert _refused(body)


@_SETTINGS
@hypothesis.given(_allowed())
def test_accepts_listed_codes_where_word_writes_them(body: str) -> None:
    """Checks fields, nesting, text boxes and tracked edits."""
    assert not _refused(body)


@_SETTINGS
@hypothesis.given(st.lists(_ANYTHING, max_size=4).map("".join))
def test_reads_any_structure_without_failing(body: str) -> None:
    """Checks that the only failure is a refusal."""
    with contextlib.suppress(errors.RefusedError):
        _refused(body)
