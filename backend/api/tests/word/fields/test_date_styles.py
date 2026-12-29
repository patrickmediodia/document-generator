"""Tests the picture and language that each date is written with."""

import documents
from lxml import etree
import pytest

from app import errors
from app.word import check
from app.word import results
from app.word.fields import date_styles
from app.word.fields import field_list


def _date(picture: str = "d MMMM yyyy", lid: str = "", run: str = "") -> str:
    """Builds a date control tagged `a`.

    Returns:
        The control's XML.
    """
    language = f'<w:lid w:val="{lid}"/>' if lid else ""
    kind = (
        f'<w:date><w:dateFormat w:val="{picture}"/>{language}</w:date>'
        if picture
        else "<w:date/>"
    )
    text = f'<w:r><w:rPr><w:lang w:val="{run}"/></w:rPr><w:t>x</w:t></w:r>'
    return documents.control(kind, content=text, tag="a")


def _styles(language: str) -> dict[str, str | bytes]:
    defaults = (
        "<w:docDefaults><w:rPrDefault><w:rPr>"
        f'<w:lang w:val="{language}"/>'
        "</w:rPr></w:rPrDefault></w:docDefaults>"
    )
    return {"word/styles.xml": documents.part("styles", defaults)}


def _examine(body: str, default: str = "") -> results.Accepted:
    content = documents.docx(
        f"<w:p>{body}</w:p>",
        parts=_styles(default) if default else None,
        links=(("styles", "styles.xml"),) if default else (),
    )
    result = check.examine(content)
    assert isinstance(result, results.Accepted), result
    return result


@pytest.mark.parametrize(
    ("body", "default", "language"),
    [
        (_date(lid="pl-PL", run="de-DE"), "fr-FR", "pl-PL"),
        (_date(run="de-DE"), "fr-FR", "de-DE"),
        (_date(), "fr-FR", "fr-FR"),
        (_date(), "", None),
        (_date(lid="x" * 36), "fr-FR", "fr-FR"),
    ],
    ids=["control", "text", "document", "none", "too-long"],
)
def test_finds_the_language_of_a_date(
    body: str, default: str, language: str | None
) -> None:
    """Checks the order in which a language is looked for."""
    assert [style.language for style in _examine(body, default).dates] == [
        language
    ]


@pytest.mark.parametrize(
    ("picture", "kept"),
    [("y" * 100, "y" * 100), ("y" * 101, None), ("", None)],
    ids=["at-the-limit", "over", "none"],
)
def test_limits_the_length_of_a_picture(picture: str, kept: str | None) -> None:
    """Checks that a longer picture gives the short format."""
    result = _examine(_date(picture))

    assert [style.picture for style in result.dates] == [kept]


def test_counts_the_places_of_each_style() -> None:
    """Checks that equal styles of one field are counted together."""
    result = _examine(_date() + _date("yyyy") + _date())

    assert [(s.field, s.picture, s.place_count) for s in result.dates] == [
        ("name:a", "d MMMM yyyy", 2),
        ("name:a", "yyyy", 1),
    ]
    assert result.place_counts == {"name:a": 3}


def test_limits_the_number_of_styles(monkeypatch: pytest.MonkeyPatch) -> None:
    """Checks that a document with too many styles is refused."""
    monkeypatch.setattr(date_styles, "MAX_STYLES", 2)
    body = "".join(_date("y" * length) for length in (1, 2, 3))
    part = etree.fromstring(documents.part("document", f"<w:p>{body}</w:p>"))

    with pytest.raises(errors.RefusedError) as refusal:
        field_list.scan([part])

    assert refusal.value.code == "contents_too_large"
