"""Tests the isolated copy-to-first-page path used by gallery preparation."""

import asyncio
from unittest import mock
import uuid

import controlled_time
import documents
import filled
import gallery_copies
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
        "Visible \u202fname\u202f\u200e",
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
_TRACKED = ("ins", "del", "moveTo", "moveFrom")


def _marked(mark: str) -> str:
    """Returns a break whose paragraph mark is tracked."""
    return _break(f'<w:rPr><w:{mark} w:id="1" w:author="a"/></w:rPr>' + _TALL)


def _alternative(content: str) -> str:
    return (
        '<mc:AlternateContent><mc:Choice Requires="w14">'
        f"{content}</mc:Choice></mc:AlternateContent>"
    )


def _cell(content: str) -> str:
    return f"<w:tbl><w:tr><w:tc>{content}</w:tc></w:tr></w:tbl>"


def _boxed(content: str) -> str:
    return (
        "<w:p><w:r><w:pict>"
        '<v:textbox xmlns:v="urn:schemas-microsoft-com:vml"><w:txbxContent>'
        f"{content}</w:txbxContent></v:textbox></w:pict></w:r></w:p>"
    )


_FOREIGN = 'xmlns:x="urn:example:other"'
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
    **{
        f"paragraph mark {mark}": (_marked(mark) + _LETTER, b"5760 11520")
        for mark in _TRACKED
    },
    "foreign section": (
        _break(f"<x:sectPr {_FOREIGN}/>") + _TALL,
        b"5760 11520",
    ),
    "foreign size": (
        _section(f"<x:pgSz {_FOREIGN}/>" + _size("5760", "11520")),
        b"5760 11520",
    ),
    "wrapped later section": (
        _FIRST_WIDE + _alternative(_TALL),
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


_FIRST = _break(_TALL)
# Writer also reads the names of Strict Open XML.
_STRICT = 'xmlns:s="http://purl.oclc.org/ooxml/wordprocessingml/main"'
_STRICT_SIZE = f'<s:pgSz {_STRICT} s:w="5760" s:h="11520"/>'
_SEPARATOR = "<w:rPr><w:specVanish/></w:rPr>"
_UNUSUAL_PLACES = {
    **{
        f"break in {change}": (
            f'<w:{change} w:id="1" w:author="a">{_FIRST}</w:{change}>' + _LETTER
        )
        for change in _TRACKED
    },
    "break in alternative content": _alternative(_FIRST) + _LETTER,
    "break in a table cell": _cell(_FIRST) + _LETTER,
    "break in a text box": _boxed(_FIRST) + _LETTER,
    "break in an unknown element": f"<w:unknown>{_FIRST}</w:unknown>" + _LETTER,
    "alternative section in a break": _break(_alternative(_TALL)) + _LETTER,
    "alternative final section": _alternative(_TALL),
    "alternative size": _section(_alternative(_size("5760", "11520"))),
    "strict size": _section(_STRICT_SIZE),
    "strict section": f"<s:sectPr {_STRICT}>{_STRICT_SIZE}</s:sectPr>",
    "two sections in one paragraph": _break(_TALL + _LETTER) + _LETTER,
    "specVanish on the break": (
        _break("<w:rPr><w:specVanish/></w:rPr>" + _TALL) + _LETTER
    ),
    "style separator before the break": (
        f"<w:p><w:pPr>{_SEPARATOR}</w:pPr></w:p>" + _FIRST + _LETTER
    ),
    "specVanish on a run of the break": (
        f"<w:p><w:pPr>{_TALL}</w:pPr><w:r>{_SEPARATOR}</w:r></w:p>" + _LETTER
    ),
    "specVanish in second settings": (
        f"<w:p><w:pPr>{_TALL}</w:pPr><w:pPr>{_SEPARATOR}</w:pPr></w:p>"
        + _LETTER
    ),
    "framed break": _break("<w:framePr/>" + _TALL) + _LETTER,
    "two final sections": _TALL + _LETTER,
    "text after the final section": _TALL + documents.paragraph("after"),
    "two sizes": _section(_size("5760", "11520") + _size("15840", "12240")),
}


@pytest.mark.parametrize("body", _UNUSUAL_PLACES.values(), ids=_UNUSUAL_PLACES)
def test_unusual_place(body: str) -> None:
    """A section or size that Writer may skip gets no picture."""
    assert sizing.dimensions(documents.docx(body)) == b""


@pytest.mark.parametrize(
    ("closing", "size"),
    [("", b"5760 11520"), ("<w:sdtContent/>", b"")],
    ids=["undamaged", "damaged"],
)
def test_break_in_a_control(closing: str, size: bytes) -> None:
    """The copy takes a break out of an undamaged content control."""
    control = documents.control(documents.TEXT, _FIRST)
    source = documents.docx(
        control.replace("</w:sdt>", closing + "</w:sdt>") + gallery_copies.END
    )
    assert sizing.dimensions(gallery_copies.make(source)[0]) == size


@pytest.mark.parametrize(
    "section",
    [_section(_size("0", "0")), _alternative(_TALL)],
    ids=["unusable size", "unusual place"],
)
def test_keeps_the_pdf(section: str) -> None:
    """A page that gets no picture leaves the published PDF intact."""
    source = documents.docx(documents.paragraph("{{name}}") + section)
    running = mock.Mock(spec=converters.Converters)
    running.prepare.return_value = b"pdf"
    publish = mock.AsyncMock(return_value=True)
    with pytest.raises(errors.RefusedError):
        asyncio.run(_renderer(running).render(_ID, source, publish))
    publish.assert_awaited_once_with(b"pdf")
    running.prepare.assert_awaited_once()


_NO_BODY = {"word/document.xml": documents.part("document", "")}


@pytest.mark.parametrize(
    "document",
    [b"no package", documents.docx(parts=_NO_BODY)],
    ids=["not a package", "no body"],
)
def test_nothing_to_measure(document: bytes) -> None:
    """A file without a body to read gets no picture."""
    assert sizing.dimensions(document) == b""


def test_failed_picture() -> None:
    """A failed export of the picture leaves the published PDF intact."""
    running = mock.Mock(spec=converters.Converters)
    running.prepare.side_effect = [
        b"pdf",
        errors.RefusedError(*converters.FAILED),
    ]
    publish = mock.AsyncMock(return_value=True)
    source = documents.docx(documents.paragraph("{{name}}") + _LETTER)
    with pytest.raises(errors.RefusedError):
        asyncio.run(_renderer(running).render(_ID, source, publish))
    publish.assert_awaited_once_with(b"pdf")
    assert running.prepare.await_count == 2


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
