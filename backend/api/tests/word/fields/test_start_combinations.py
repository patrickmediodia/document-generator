"""Tests rules of starts on generated controls, forms and wrappers."""

from typing import NamedTuple

import documents
import filled
import hypothesis
from hypothesis import strategies as st
from lxml import etree
import start_documents as built

_MATH = 'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"'
# What can stand beside the paragraphs of a control, showing a word.
_BESIDE = {
    "nothing": "",
    "run": "<w:r><w:t>oldrun</w:t></w:r>",
    "equation": f"<m:oMath {_MATH}><m:r><m:t>oldmath</m:t></m:r></m:oMath>",
    "chunk": "<w:contentPart/>",
}
_AROUND = {
    "nothing": "{0}",
    "cell": "<w:tc>{0}</w:tc>",
    "custom": "<w:customXml>{0}</w:customXml>",
    "marks": (
        '<w:bookmarkStart w:id="7" w:name="m"/>{0}<w:bookmarkEnd w:id="7"/>'
    ),
}
# What each kind shows, and a different answer for it.
_SHOWN = {
    "text": "oldtext",
    "dropdown": "Red",
    "combo": "oldcombo",
    "date": "15 September 2026",
}
_CHANGED: dict[str, str] = {
    "text": "new",
    "dropdown": "Green",
    "combo": "new",
    "date": "2027-01-02",
    "marker": "new",
}
_PROPERTIES = {
    "text": documents.TEXT,
    "dropdown": documents.choices("dropDownList", ("Red", "r"), ("Green", "g")),
    "combo": documents.choices("comboBox", ("Red", "r"), ("Green", "g")),
    "date": (
        '<w:date w:fullDate="2026-09-15T00:00:00Z">'
        '<w:dateFormat w:val="d MMMM yyyy"/><w:lid w:val="en-GB"/></w:date>'
    ),
    "checkbox": documents.CHECKBOX,
}


class _Form(NamedTuple):
    """One saved form of a field: what it is and what is around it."""

    kind: str
    beside: str
    around: str

    def write(self, tag: str) -> str:
        if self.kind == "marker":
            return documents.paragraph(f"{{{{{tag}}}}}")
        shown = documents.paragraph(_SHOWN.get(self.kind, "\u2610"))
        # A check box with words beside its symbol is no field.
        beside = "" if self.kind == "checkbox" else _BESIDE[self.beside]
        content = _AROUND[self.around].format(shown + beside)
        return documents.control(_PROPERTIES[self.kind], content, tag=tag)


_FORMS = st.builds(
    _Form,
    st.sampled_from([*_PROPERTIES, "marker"]),
    st.sampled_from(list(_BESIDE)),
    st.sampled_from(list(_AROUND)),
)
# A field's first form, and its second if a text box saves it twice.
_FIELDS = st.lists(
    st.tuples(_FORMS, st.none() | _FORMS), min_size=1, max_size=3
)


def _document(described: list[tuple[_Form, _Form | None]]) -> bytes:
    body = ""
    for number, (first, second) in enumerate(described):
        tag = f"f{number}"
        if second is None:
            body += first.write(tag)
            continue
        body += (
            "<mc:AlternateContent>"
            f'<mc:Choice Requires="wps">{first.write(tag)}</mc:Choice>'
            f"<mc:Fallback>{second.write(tag)}</mc:Fallback>"
            "</mc:AlternateContent>"
        )
    return documents.docx(body)


def _controls(data: bytes, tag: str) -> list[bytes]:
    root = filled.part(data)
    return [
        etree.tostring(node)
        for node in filled.find(root, ".//w:sdt")
        if [
            found.get(filled.qualified("w:val"))
            for found in filled.find(node, "w:sdtPr/w:tag")
        ]
        == [tag]
    ]


_SETTINGS = hypothesis.settings(
    max_examples=200,
    derandomize=True,
    deadline=None,
    suppress_health_check=[hypothesis.HealthCheck.too_slow],
)


@_SETTINGS
@hypothesis.given(_FIELDS)
def test_starts_sent_back_change_no_field_that_has_one(
    described: list[tuple[_Form, _Form | None]],
) -> None:
    """Checks that the starts are accepted and keep their controls."""
    source = _document(described)
    found = built.scan(source)
    starts = built.starts(found)

    data = filled.fill(source, built.answers(found))

    for number, (first, _) in enumerate(described):
        start = starts.get(f"name:f{number}", "")
        if not start:
            continue
        allowed = (
            "2026-09-15" if first.kind == "date" else _SHOWN.get(first.kind)
        )
        assert start == allowed
        assert _controls(data, f"f{number}") == _controls(source, f"f{number}")


@_SETTINGS
@hypothesis.given(_FIELDS)
def test_changed_answers_leave_no_old_text(
    described: list[tuple[_Form, _Form | None]],
) -> None:
    """Checks every answer changed, where both forms are of one kind."""
    # A second form of another kind is not filled.
    alike = [
        (first, second if second and second.kind == first.kind else None)
        for first, second in described
    ]
    source = _document(alike)
    sent: dict[str, str | bool] = {
        f"name:f{number}": _CHANGED.get(first.kind, True)
        for number, (first, _) in enumerate(alike)
    }

    data = filled.fill(source, sent)

    text = "".join(str(piece) for piece in filled.part(data).itertext())
    for old in ("old", "Red", "September", "{{"):
        assert old not in text
