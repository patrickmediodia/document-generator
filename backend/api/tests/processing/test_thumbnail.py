"""Tests the isolated copy-to-first-page path used by gallery preparation."""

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
from app.processing.pdf import converters
from app.processing.pdf import previews
from app.word import sizing

_LETTER = '<w:sectPr><w:pgSz w:w="12240" w:h="15840"/></w:sectPr>'
_WIDE = (
    '<w:sectPr><w:pgSz w:w="15840" w:h="12240" '
    'w:orient="landscape"/></w:sectPr>'
)
_FIRST_WIDE = "<w:p><w:pPr>" + _WIDE + "</w:pPr></w:p>"
_ID = uuid.UUID(int=1)


def _renderer(running: converters.Converters) -> previews.Renderer:
    queue = work_queue.WorkQueue(
        at_once=1, places=1, wait_seconds=1, busy=document_maker.BUSY
    )
    return previews.Renderer(checking.DocumentPrograms(), queue, running)


@pytest.mark.parametrize("existing", [True, False])
def test_same_copy(existing: bool) -> None:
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
    assert filled.paragraphs(filled.part(document))[:2] == [
        "Visible {{name}}",
        "Private",
    ]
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


def _size(width: str, height: str, extra: str = "") -> str:
    return f'<w:pgSz w:w="{width}" w:h="{height}"{extra}/>'


def _section(content: str) -> str:
    return f"<w:sectPr>{content}</w:sectPr>"


def _break(section: str) -> str:
    return f"<w:p><w:pPr>{section}</w:pPr></w:p>"


def _kind(kind: str) -> str:
    return f'<w:type w:val="{kind}"/>'


_TALL = _section(_size("5760", "11520"))
_BOXED = (
    "<w:p><w:r><w:pict>"
    '<v:textbox xmlns:v="urn:schemas-microsoft-com:vml"><w:txbxContent>'
    + _break(_TALL)
    + "</w:txbxContent></v:textbox></w:pict></w:r></w:p>"
)
_SIZES = {
    "no section": ("", b"12240 15840"),
    "no size": (_section(""), b"12240 15840"),
    "landscape without orientation": (
        _section(_size("15840", "12240")),
        b"15840 12240",
    ),
    "orientation against the size": (
        _section(_size("12240", "15840", ' w:orient="landscape"')),
        b"12240 15840",
    ),
    "smallest": (_section(_size("2880", "2880")), b"2880 2880"),
    "largest": (_section(_size("31680", "31680")), b"31680 31680"),
    **{
        kind: (
            _FIRST_WIDE + _section(_kind(kind) + _size("12240", "15840")),
            b"15840 12240",
        )
        for kind in ("continuous", "nextColumn", "oddPage", "evenPage")
    },
    "continuous first break": (
        _break(_section(_kind("continuous") + _size("5760", "11520")))
        + _LETTER,
        b"5760 11520",
    ),
    "first break without size": (
        _break(_section(_kind("continuous"))) + _WIDE,
        b"12240 15840",
    ),
    "tracked page setup": (
        _section(
            _size("15840", "12240")
            + '<w:sectPrChange w:id="1" w:author="a"><w:sectPr>'
            + _size("12240", "15840")
            + "</w:sectPr></w:sectPrChange>"
        ),
        b"15840 12240",
    ),
    "break in a table cell": (
        "<w:tbl><w:tr><w:tc>"
        + _break(_TALL)
        + "</w:tc></w:tr></w:tbl>"
        + _LETTER,
        b"5760 11520",
    ),
    "break in a text box": (_BOXED + _LETTER, b"12240 15840"),
    "two final sections": (_TALL + _LETTER, b"12240 15840"),
    "two sizes": (
        _section(_size("5760", "11520") + _size("15840", "12240")),
        b"15840 12240",
    ),
}


@pytest.mark.parametrize(("body", "size"), _SIZES.values(), ids=_SIZES)
def test_page_size(body: str, size: bytes) -> None:
    """The picture takes the size that Writer gives page one."""
    assert sizing.dimensions(documents.docx(body)) == size


@pytest.mark.parametrize(
    "size",
    [
        _size("0", "15840"),
        _size("12240", "0"),
        _size("2879", "15840"),
        _size("12240", "31681"),
        _size("210mm", "297mm"),
        _size("12240.5", "15840"),
        _size("012240", "15840"),
        _size("-12240", "15840"),
        '<w:pgSz w:w="12240"/>',
        '<w:pgSz w:h="15840"/>',
    ],
)
def test_unusable_size(size: str) -> None:
    """A size that is not in usable whole twips gets no picture."""
    assert sizing.dimensions(documents.docx(_section(size))) == b""


def test_keeps_the_pdf() -> None:
    """An unusable page size leaves the published PDF intact."""
    source = documents.docx(
        documents.paragraph("{{name}}") + _section(_size("0", "0"))
    )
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
