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
