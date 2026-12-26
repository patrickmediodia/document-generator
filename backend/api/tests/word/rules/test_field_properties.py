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
from app.word.rules import instructions

_NAMESPACES = (
    'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
    'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
    'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math" '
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
        instructions.check(root)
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


def _ordinary_text(text: str) -> _Node:
    def render(deleted: bool) -> str:
        element = "w:delText" if deleted else "w:t"
        return f"<w:r><{element}>{text}</{element}></w:r>"

    return render


def _in_run_branches(node: _Node) -> _Node:
    both = _branch("Choice", node)(node)
    return _inside("w:r")(both)


# Places that can hold text inside a code.
_TEXT_PLACES = st.sampled_from(
    [
        lambda node: node,
        lambda node: _inside("m:oMath")(_inside("m:r")(node)),
        _in_run_branches,
        lambda node: _inside("w:r")(
            _inside('x:a mc:ProcessContent="x:a"')(node)
        ),
        _inside("x:aPr"),
    ]
)


def _placed_text(text: str) -> st.SearchStrategy[_Node]:
    return _TEXT_PLACES.map(lambda place: place(_ordinary_text(text)))


_CHANGES = [_inside("w:ins"), _inside("w:moveTo"), _deletion]


def _branch_alone(chosen: str) -> _Wrapper:
    return _branch(chosen, _nothing)


# Ways in which some version of the text leaves the content out.
_REMOVABLE = st.one_of(
    st.sampled_from(_CHANGES),
    st.sampled_from(["Choice", "Fallback"]).map(_branch_alone),
)
# Places where Word writes no field, so any field element refuses.
_MISPLACED = st.sampled_from(
    [
        _inside("x:a"),
        _inside("w:r"),
        _inside("w:pPr"),
        _inside('w:fldSimple w:instr="="'),
    ]
)
_NAMES = st.sampled_from([_page_code, _text(" QUOTE "), _text(" PA")])
# Content that could change how a field reads.
_DECOYS = st.sampled_from(
    [
        _text(" \\h "),
        _mark("end"),
        _mark("begin"),
        _join(_page_code, _mark("end")),
        _field(_page_code),
        _ordinary_text("a"),
        _raw("<w:r><w:tab/></w:r>"),
    ]
)


def _wrapped(node: _Node, wrappers: list[_Wrapper]) -> _Node:
    for wrapper in wrappers:
        node = wrapper(node)
    return node


@st.composite
def _decoy(draw: st.DrawFn) -> _Node:
    """Content that some version of the text leaves out.

    Returns:
        Mostly a listed name, which hides nothing once it is left out.
    """
    if draw(st.integers(0, 3)):
        return _wrapped(draw(_NAMES), [draw(_REMOVABLE)])
    wrappers = draw(st.lists(st.one_of(_REMOVABLE, _MISPLACED), max_size=2))
    return _wrapped(draw(_DECOYS), [draw(_REMOVABLE), *wrappers])


@st.composite
def _shown_part(draw: st.DrawFn, node: _Node) -> _Node:
    """Wraps a part of a code so that some version of the text still has it.

    Returns:
        The wrapped part.
    """
    shown = st.one_of(
        st.sampled_from(_CHANGES),
        st.sampled_from(["Choice", "Fallback"]).map(_branch_alone),
        st.sampled_from([_page_code, _nothing]).map(
            lambda other: _branch("Fallback", other)
        ),
    )
    return _wrapped(node, draw(st.lists(shown, max_size=2)))


_FORBIDDEN = st.sampled_from(
    [
        " INCLUDEPICTURE https://example.invalid/a ",
        " DDEAUTO a b ",
        " HYPERLINK file:///a.invalid ",
    ]
)
_CONTAINERS = st.sampled_from(
    [
        "<w:p>{}</w:p>",
        "<w:tbl><w:tr><w:tc><w:p>{}</w:p></w:tc></w:tr></w:tbl>",
        "<w:sdt><w:sdtContent><w:p>{}</w:p></w:sdtContent></w:sdt>",
        (
            "<w:p><w:r><w:pict><x:b><w:txbxContent><w:p>{}</w:p>"
            "</w:txbxContent></x:b></w:pict></w:r></w:p>"
        ),
        "<w:ins><w:p>{}</w:p></w:ins>",
    ]
)


@st.composite
def _forbidden_somewhere(draw: st.DrawFn) -> tuple[str, str]:
    """A forbidden code among decoys, and the same with a listed code instead.

    Returns:
        Both bodies. The second shows whether the code is why the first is
        refused.
    """
    code = draw(_FORBIDDEN)
    cuts = sorted(draw(st.lists(st.integers(1, len(code) - 1), max_size=2)))
    ends = [0, *cuts, len(code)]
    ordinary = draw(st.integers(0, 2)) == 0
    forbidden: list[_Node] = []
    listed: list[_Node] = []
    for start, end in itertools.pairwise(ends):
        decoys = draw(st.lists(_decoy(), max_size=1))
        word = " DATE " if start == 0 else " \\h "
        part = code[start:end]
        node = draw(_placed_text(part)) if ordinary else _text(part)
        forbidden += [*decoys, draw(_shown_part(node))]
        listed += [*decoys, _text(word)]
    after = draw(st.lists(_decoy(), max_size=1))
    around = draw(_CONTAINERS)
    return (
        around.format(_field(*forbidden, *after)(False)),
        around.format(_field(*listed, *after)(False)),
    )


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
    # A change to the name of a field that holds another one is refused: one
    # choice would leave the inner field to name it.
    if not holds_field and draw(st.booleans()):
        if draw(st.booleans()):
            other = _text(draw(_LISTED).name)
            name = _join(_deletion(other), _inside("w:ins")(name))
        else:
            # Two neighbouring changes by one author, which Word shows as one.
            one = _inside('w:ins w:author="a"')
            middle = len(words.name) // 2
            name = _join(
                one(_text(words.name[:middle])),
                one(_text(words.name[middle:])),
            )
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
    edit = st.sampled_from([None, *_CHANGES])
    shown = _ordinary_text(draw(st.sampled_from(["1", "DATE", " "])))
    wrap = draw(edit)
    result: list[_Node] = [shown if wrap is None else wrap(shown)]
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
    """Listed fields in one of the places that hold them.

    Returns:
        The body.
    """
    fields = draw(st.lists(_allowed_field(), min_size=1, max_size=3))
    return draw(_CONTAINERS).format(_join(*fields)(False))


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


def test_refuses_a_forbidden_code_in_any_version() -> None:
    """Checks that no structure hides a code that some version shows."""
    for_the_code: list[bool] = []

    def refuses(bodies: tuple[str, str]) -> None:
        forbidden, listed = bodies
        assert _refused(forbidden)
        for_the_code.append(not _refused(listed))

    _SETTINGS(hypothesis.given(_forbidden_somewhere())(refuses))()
    # Otherwise most examples are refused before any code is read.
    assert sum(for_the_code) > len(for_the_code) / 2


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


# Names that hold nothing a reader sees, so letters in them are no part of a
# code. The generator leaves them out.
_UNSEEN = "fldData"
_KNOWN_NAMES = [
    f"{prefix}:{name}"
    for prefix, name in (
        ("w", "r"),
        ("w", "p"),
        ("w", "t"),
        ("w", "instrText"),
        ("w", "hyperlink"),
        ("w", "sdtContent"),
        ("w", "ins"),
        ("w", "del"),
        ("w", "fldSimple"),
        ("w", "drawing"),
        ("w", "pict"),
        ("w", "object"),
        ("w", "txbxContent"),
        ("w", "bookmarkStart"),
        ("w", "rPr"),
        ("w", "pPr"),
        ("m", "oMath"),
        ("m", "r"),
        ("m", "t"),
        ("m", "rPr"),
        ("m", "f"),
        ("mc", "AlternateContent"),
        ("mc", "Choice"),
        ("mc", "Fallback"),
    )
]
_MADE_UP_NAMES = st.builds(
    lambda prefix, name, ending: f"{prefix}:{name}{ending}",
    st.sampled_from(["w", "m", "x", "mc"]),
    st.text("abcdefgh", min_size=1, max_size=4),
    st.sampled_from(["", "Pr"]),
).filter(lambda name: not name.endswith(_UNSEEN))
_NAMES_AROUND = st.one_of(st.sampled_from(_KNOWN_NAMES), _MADE_UP_NAMES)


# The properties among the names that are accepted in a code.
_PROPERTY_NAMES = frozenset(["w:rPr", "w:pPr", "m:rPr"])


@st.composite
def _assembled(draw: st.DrawFn) -> str:
    """A code that holds content in elements drawn from anywhere.

    Returns:
        The body: a name, the content and more of the name, so that the field
        is allowed only if the content counts for nothing.
    """
    text = draw(st.booleans())
    content = draw(
        st.sampled_from(
            ["a", "<w:t>a</w:t>", "<m:t>a</m:t>", "<w:delText>a</w:delText>"]
            if text
            else ["<w:tab/>", "<w:br/>", '<w:sym w:char="41"/>']
        )
    )
    names = st.lists(_NAMES_AROUND, max_size=4)
    if not text:
        # Properties hold settings, such as tab stops, and nothing shown.
        names = names.filter(_PROPERTY_NAMES.isdisjoint)
    for name in draw(names):
        content = f"<{name}>{content}</{name}>"
    if draw(st.booleans()):
        content = f"<w:r>{content}</w:r>"
    field = _field(_text("PA"), _raw(content), _text("GE"))(False)
    return draw(_CONTAINERS).format(field)


@_SETTINGS
@hypothesis.given(_assembled())
def test_refuses_content_in_a_code_from_elements_of_any_name(
    body: str,
) -> None:
    """Checks that no element hides what stands in a code."""
    assert _refused(body)
