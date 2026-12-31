"""Tests the isolated blank-to-first-page path used by gallery preparation."""

import asyncio
from unittest import mock
import uuid

import controlled_time
import documents
import filled
import pytest

from app import errors
from app.processing import checking
from app.processing import document_maker
from app.processing import work_queue
from app.processing.pdf import blank
from app.processing.pdf import converters
from app.word import sizing

_LETTER = '<w:sectPr><w:pgSz w:w="12240" w:h="15840"/></w:sectPr>'
_WIDE = (
    '<w:sectPr><w:pgSz w:w="15840" w:h="12240" '
    'w:orient="landscape"/></w:sectPr>'
)
_FIRST_WIDE = "<w:p><w:pPr>" + _WIDE + "</w:pPr></w:p>"
_ID = uuid.UUID(int=1)


def _renderer(running: converters.Converters) -> blank.Renderer:
    queue = work_queue.WorkQueue(
        at_once=1, places=1, wait_seconds=1, busy=document_maker.BUSY
    )
    return blank.Renderer(checking.DocumentPrograms(), queue, running)


@pytest.mark.parametrize("existing", [True, False])
def test_same_blank(existing: bool) -> None:
    """Checks the actual isolated fill, first section and PNG-only recovery."""
    control = documents.control(
        documents.TEXT, documents.paragraph_run("Private"), tag="owner"
    )
    source = documents.docx(
        documents.paragraph("Visible {{name}}")
        + f"<w:p>{control}</w:p>"
        + _FIRST_WIDE
        + _LETTER
    )
    running = mock.Mock(spec=converters.Converters)
    running.prepare.side_effect = [b"png"] if existing else [b"pdf", b"png"]
    publish = mock.AsyncMock(return_value=True)
    result = asyncio.run(
        _renderer(running).render(_ID, source, None if existing else publish)
    )
    assert result == b"png"
    document = running.prepare.await_args.args[1]
    assert filled.paragraphs(filled.part(document))[:2] == ["Visible ", ""]
    picture = mock.call(_ID, document, (512, 396))
    if existing:
        publish.assert_not_awaited()
        assert running.prepare.await_args_list == [picture]
    else:
        publish.assert_awaited_once_with(b"pdf")
        assert running.prepare.await_args_list == [
            mock.call(_ID, document),
            picture,
        ]


@pytest.mark.parametrize(
    "extra",
    [
        "",
        _LETTER + _LETTER,
        _LETTER.replace("12240", "31681"),
        _LETTER.replace("12240", "1224"),
        _WIDE.replace("landscape", "portrait"),
        _FIRST_WIDE.replace("<w:pgSz", '<w:type w:val="continuous"/><w:pgSz')
        + _LETTER,
        '<w:p><w:fldSimple w:instr="DATE"/></w:p>' + _LETTER,
        "<w:p><w:r><w:instrText>PAGE</w:instrText></w:r></w:p>" + _LETTER,
        "<w:p><w:r><w:t>{{dangling</w:t></w:r></w:p>" + _LETTER,
        "<w:p>" + documents.control(documents.DATE) + "</w:p>" + _LETTER,
    ],
)
def test_unsafe_picture(extra: str) -> None:
    """Ambiguous pages and unsafe fields have no eligible picture size."""
    assert sizing.dimensions(documents.docx(extra)) == b""


def test_missing_size() -> None:
    """An unsafe first page leaves the published PDF intact."""
    source = documents.docx(documents.paragraph("{{name}}"))
    running = mock.Mock(spec=converters.Converters)
    running.prepare.return_value = b"pdf"
    publish = mock.AsyncMock(return_value=True)
    with pytest.raises(errors.RefusedError):
        asyncio.run(_renderer(running).render(_ID, source, publish))
    publish.assert_awaited_once_with(b"pdf")
    running.prepare.assert_awaited_once()


def test_shared_deadline() -> None:
    """Two exports shorter than 20 seconds each can still exceed the limit."""
    loop = controlled_time.Loop()
    running = mock.Mock(spec=converters.Converters)

    async def export(*args: object) -> bytes:
        loop.now += 11
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        return b"pdf" if len(args) == 2 else b"late"

    running.prepare.side_effect = export
    publish = mock.AsyncMock(return_value=True)
    source = documents.docx(documents.paragraph("{{name}}") + _LETTER)
    with (
        asyncio.Runner(loop_factory=lambda: loop) as runner,
        pytest.raises(errors.RefusedError),
    ):
        runner.run(_renderer(running).render(_ID, source, publish))
    publish.assert_awaited_once_with(b"pdf")
    assert running.prepare.await_count == 2


_DATE = '<w:date w:fullDate="2034-04-02T00:00:00Z"/><w:dataBinding/>'
_BOX = (
    '<w14:checkbox><w14:checked w14:val="1"/>'
    '<w14:uncheckedState w14:val="2612" w14:font="Wingdings"/>'
    "</w14:checkbox>"
)
_LIST = (
    '<w:dropDownList w:lastValue="secret">'
    '<w:listItem w:value="secret" w:displayText="Saved"/></w:dropDownList>'
)
_COMBO = (
    '<w:placeholder><w:docPart w:val="prompt"/></w:placeholder>'
    "<w:showingPlcHdr/><w:comboBox/>"
)


def test_static_controls() -> None:
    """No saved answers, prompts or live settings reach either export."""
    date = documents.control(_DATE, documents.paragraph_run("April"), tag="day")
    box = documents.control(_BOX, documents.paragraph_run("☒"), tag="agree")
    choice = documents.control(_LIST, documents.paragraph("Saved"))
    combo = documents.control(_COMBO, documents.paragraph_run("Pick one"))
    source = documents.docx(
        "<w:p>" + documents.paragraph_run("Offer") + date + box + "</w:p>"
        f"<w:tbl><w:tr><w:tc>{choice}</w:tc></w:tr></w:tbl>" + _LETTER,
        parts={
            "word/header1.xml": documents.part(
                "hdr", f"<w:p>{combo}{box}</w:p>"
            ),
            "word/footer1.xml": documents.part("ftr", f"<w:p>{date}</w:p>"),
        },
        links=(("header", "header1.xml"), ("footer", "footer1.xml")),
    )
    running = mock.Mock(spec=converters.Converters)
    running.prepare.side_effect = [b"pdf", b"png", b"retry"]
    publish = mock.AsyncMock(return_value=True)
    assert (
        asyncio.run(_renderer(running).render(_ID, source, publish)) == b"png"
    )
    assert asyncio.run(_renderer(running).render(_ID, source, None)) == b"retry"
    document = running.prepare.await_args.args[1]
    picture = mock.call(_ID, document, (396, 512))
    publish.assert_awaited_once_with(b"pdf")
    assert running.prepare.await_args_list == [
        mock.call(_ID, document),
        picture,
        picture,
    ]
    for part, expected in (
        ("document", ["Offer☐", ""]),
        ("header1", ["☐"]),
        ("footer1", [""]),
    ):
        root = filled.part(document, f"word/{part}.xml")
        assert not filled.find(root, ".//w:sdt")
        assert filled.paragraphs(root) == expected
    assert filled.find(filled.part(document), ".//w:tc/w:p")


@pytest.mark.parametrize(
    "control",
    [
        documents.control(_DATE + _BOX),
        documents.control(_DATE + "<w:richText/>"),
        '<mc:AlternateContent><mc:Choice Requires="wps">'
        + documents.control(_BOX, tag="agree")
        + "</mc:Choice><mc:Fallback>"
        + documents.control(documents.TEXT, tag="agree")
        + "</mc:Fallback></mc:AlternateContent>",
        documents.control(_LIST, lock="contentLocked"),
        documents.control(_DATE).replace("</w:sdt>", "<w:sdtContent/></w:sdt>"),
    ],
)
def test_ambiguous_control(control: str) -> None:
    """Unsafe blanks cannot reach even the first conversion."""
    source = documents.docx(
        documents.paragraph("{{name}}") + f"<w:p>{control}</w:p>" + _LETTER
    )
    running = mock.Mock(spec=converters.Converters)
    publish = mock.AsyncMock(return_value=True)
    with pytest.raises(errors.RefusedError):
        asyncio.run(_renderer(running).render(_ID, source, publish))
    running.prepare.assert_not_awaited()
    publish.assert_not_awaited()
