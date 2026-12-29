"""Tests the finding of fields on random text and markup.

`derandomize` fixes the seed, so every run draws the same examples.
"""

from collections.abc import Sequence
import itertools

import documents
import hypothesis
from hypothesis import strategies as st
from lxml import etree

from app import errors
from app.word.fields import field_list
from app.word.places import place_finder
from app.word.places import places

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_SETTINGS = hypothesis.settings(
    max_examples=500,
    derandomize=True,
    deadline=None,
    suppress_health_check=[hypothesis.HealthCheck.too_slow],
)


def _part(body: str) -> etree._Element:
    return etree.fromstring(
        documents.part("document", f"<w:body>{body}</w:body>")
    )


def _paragraph(runs: Sequence[str]) -> etree._Element:
    root = _part("<w:p/>")
    for text in runs:
        run = etree.SubElement(root[0][0], f"{_W}r")
        etree.SubElement(run, f"{_W}t").text = text
    return root


def _scan(root: etree._Element) -> field_list.Scan | tuple[str, str]:
    try:
        return field_list.scan([root])
    except errors.RefusedError as error:
        return error.code, error.message


def _places(root: etree._Element) -> list[tuple[str, int, str]]:
    """Says where each marker starts in the text, and what it covers.

    Returns:
        The key, start and covered text of each marker.
    """
    starts: dict[etree._Element, int] = {}
    total = 0
    for element in root.iter(f"{_W}t"):
        starts[element] = total
        total += len(element.text or "")
    return [
        (
            found.key,
            starts[found.slices[0].element] + found.slices[0].start,
            "".join(
                (piece.element.text or "")[piece.start : piece.end]
                for piece in found.slices
            ),
        )
        for found in place_finder.find([root])
        if isinstance(found, places.Place)
    ]


_PIECES = st.sampled_from(
    ["{{", "}}", "{", "}", "a", "B_c", " ", "name", "\u00df", "{{x}}", "\u2003"]
)
# Any character that XML can hold, but no control characters.
_CHARACTERS = st.characters(
    exclude_categories=["Cs", "Cc"], exclude_characters="\ufffe\uffff"
)
_TEXTS = st.lists(_PIECES | st.text(_CHARACTERS, max_size=3), max_size=10).map(
    "".join
)


@st.composite
def _split(draw: st.DrawFn) -> tuple[str, list[str]]:
    """A text, and the same text cut into runs.

    Returns:
        Both.
    """
    text = draw(_TEXTS)
    cuts = sorted(draw(st.lists(st.integers(0, len(text)), max_size=6)))
    ends = [0, *cuts, len(text)]
    return text, [text[start:end] for start, end in itertools.pairwise(ends)]


@_SETTINGS
@hypothesis.given(_split())
def test_splitting_text_into_runs_changes_nothing(
    split: tuple[str, list[str]],
) -> None:
    """Checks the fields, their places and the notices."""
    text, runs = split
    whole = _paragraph([text])
    cut = _paragraph(runs)

    assert _scan(whole) == _scan(cut)
    assert _places(whole) == _places(cut)


@_SETTINGS
@hypothesis.given(st.lists(_TEXTS, max_size=6))
def test_each_marker_position_holds_its_marker(runs: list[str]) -> None:
    """Checks that filling would replace exactly the marker."""
    for key, _, marker in _places(_paragraph(runs)):
        assert marker.startswith("{{") and marker.endswith("}}")
        name = " ".join(marker[2:-2].replace("_", " ").split())
        assert key == f"name:{name.casefold()}"


_TAGS = [
    *("w:p", "w:r", "w:t", "w:tbl", "w:ins", "w:del", "w:br", "w:tab", "w:pPr"),
    *("w:sdt", "w:sdtPr", "w:sdtContent", "w:tag", "w:alias", "w:lock"),
    *("w:text", "w:date", "w:dateFormat", "w:dropDownList", "w:comboBox"),
    *("w:listItem", "w:showingPlcHdr", "w:group", "w:picture", "w:docPartObj"),
    *("w14:checkbox", "w15:repeatingSection"),
    *("mc:AlternateContent", "mc:Choice", "mc:Fallback"),
]
_VALUES = st.sampled_from(["", "a", "_", "b c", "contentLocked", "{{x}}"])
_KINDS = [
    *("w:text", "w:date", "w:dropDownList", "w:comboBox", "w14:checkbox"),
    *("w:group", "w:picture", ""),
]


@st.composite
def _element(draw: st.DrawFn, children: st.SearchStrategy[str]) -> str:
    tag = draw(st.sampled_from(_TAGS))
    value = draw(_VALUES)
    content = "".join(draw(st.lists(children, max_size=4)))
    if tag == "w:t":
        content = value + content
    attributes = " ".join(
        f"w:{name}='{value}'" for name in ("val", "value", "displayText")
    )
    return f"<{tag} {attributes}>{content}</{tag}>"


@st.composite
def _control(draw: st.DrawFn, children: st.SearchStrategy[str]) -> str:
    """A content control, with or without a kind, a tag, a lock and content.

    Returns:
        The XML.
    """
    kind = draw(st.sampled_from(_KINDS))
    listed = "List" in kind or "Box" in kind
    item = "<w:listItem w:value='1'/>" if listed else ""
    properties = f"<{kind}>{item}</{kind}>" if kind else ""
    tag = draw(st.sampled_from(["", "a", "_", "A ", "b"]))
    lock = draw(st.sampled_from(["", "<w:lock w:val='contentLocked'/>"]))
    content = "".join(draw(st.lists(children, max_size=3)))
    body = draw(
        st.sampled_from([f"<w:sdtContent>{content}</w:sdtContent>", ""])
    )
    return (
        f"<w:sdt><w:sdtPr><w:tag w:val='{tag}'/>{lock}{properties}</w:sdtPr>"
        f"{body}</w:sdt>"
    )


_MARKUP = st.lists(
    st.recursive(
        _element(st.just("")),
        lambda children: _element(children) | _control(children),
        max_leaves=15,
    ),
    max_size=4,
).map("".join)


@_SETTINGS
@hypothesis.given(_MARKUP)
def test_any_markup_is_read_or_refused(body: str) -> None:
    """Checks that reading repeats, changes nothing and keeps its limits."""
    root = _part(body)
    before = etree.tostring(root)

    first = _scan(root)

    assert _scan(root) == first
    assert etree.tostring(root) == before
    if isinstance(first, field_list.Scan):
        assert 0 < len(first.fields) <= field_list.MAX_FIELDS
        assert len(first.notices) <= field_list.MAX_NOTICES
        ids = [field.root.id for field in first.fields]
        assert len(set(ids)) == len(ids)


def _near(limit: int) -> st.SearchStrategy[int]:
    return st.sampled_from([limit - 1, limit, limit + 1])


@hypothesis.settings(_SETTINGS, max_examples=20)
@hypothesis.given(_near(field_list.MAX_FIELDS), _near(field_list.MAX_NOTICES))
def test_keeps_its_limits_on_large_documents(
    names: int, malformed: int
) -> None:
    """Checks documents near the most fields and notices."""
    body = "".join(
        documents.paragraph(f"{{{{n{number}}}}}") for number in range(names)
    )
    body += "".join(
        documents.paragraph(f"{{{{ {number}") for number in range(malformed)
    )

    found = _scan(_part(body))

    if names > field_list.MAX_FIELDS:
        assert isinstance(found, tuple)
    else:
        assert isinstance(found, field_list.Scan)
        assert len(found.fields) == names
        assert len(found.notices) == min(malformed, field_list.MAX_NOTICES)
