"""Tests rules of filling on random answers and documents.

`derandomize` fixes the seed, so every run draws the same examples.
"""

import documents
import filled
import hypothesis
from hypothesis import strategies as st
from lxml import etree

from app.word.values import run_text

_SETTINGS = hypothesis.settings(
    max_examples=200,
    derandomize=True,
    deadline=None,
    suppress_health_check=[hypothesis.HealthCheck.too_slow],
)
# Pieces that would be markup or a field if an answer were read.
_PIECES = st.sampled_from(
    ["<w:br/>", "</w:t>", "&amp;", "]]>", "{{a}}", "{{", "\r\n", "\t", " "]
)
_ANSWERS = st.lists(
    _PIECES | st.text(st.characters(), max_size=5), max_size=8
).map("".join)
_LETTER = documents.docx(
    documents.paragraph("{{a}}")
    + "<w:p>"
    + documents.control(documents.TEXT, tag="b")
    + "</w:p>"
)


def _tags(root: etree._Element) -> list[str]:
    """Lists the elements that are not part of the text of a run.

    Returns:
        The tag of each.
    """
    text = [filled.qualified(f"w:{name}") for name in ("t", "br", "tab")]
    return [str(node.tag) for node in root.iter() if node.tag not in text]


@_SETTINGS
@hypothesis.given(_ANSWERS, _ANSWERS)
def test_every_answer_is_read_back_as_plain_text(
    first: str, second: str
) -> None:
    """Checks that an answer can never become Word markup."""
    data = filled.fill(_LETTER, {"name:a": first, "name:b": second})

    root = filled.part(data)
    assert filled.paragraphs(root) == [
        run_text.clean(first),
        run_text.clean(second),
    ]
    blank = filled.part(filled.fill(_LETTER, {}))
    assert _tags(root) == _tags(blank)


_PARTS = {
    "header": ("word/header1.xml", "hdr"),
    "footer": ("word/footer1.xml", "ftr"),
    "footnotes": ("word/footnotes.xml", "footnotes"),
    "endnotes": ("word/endnotes.xml", "endnotes"),
}


@_SETTINGS
@hypothesis.given(
    st.fixed_dictionaries({kind: st.booleans() for kind in _PARTS}), _ANSWERS
)
def test_parts_without_a_filled_place_are_unchanged(
    fields: dict[str, bool], answer: str
) -> None:
    """Checks each part of a document against the upload."""
    parts: dict[str, str | bytes] = {
        "word/media/image.bin": b"\x00\x01",
        "word/styles.xml": documents.part("styles", ""),
    }
    for kind, (name, root) in _PARTS.items():
        text = "{{a}}" if fields[kind] else "plain { text }"
        parts[name] = documents.part(root, documents.paragraph(text))
    source = documents.docx(
        documents.paragraph("{{a}}"),
        parts=parts,
        links=(
            ("styles", "styles.xml"),
            *((kind, name[5:]) for kind, (name, _) in _PARTS.items()),
        ),
    )

    before = filled.entries(source)
    after = filled.entries(filled.fill(source, {"name:a": answer}))

    assert list(after) == list(before)
    held = {_PARTS[kind][0] for kind, has in fields.items() if has}
    assert {name for name in before if before[name] != after[name]} == (
        held | {"word/document.xml"}
    )
