"""Real documents through the real LibreOffice and fonts."""

from collections.abc import Iterator, Sequence
from concurrent import futures
import io
import itertools
import struct
import time
import zipfile

import containers
import pdf_reading
import samples
import steps

PHOTO = (400, 300)
LETTER = samples.document(
    samples.paragraph("Dear Alex Example,"),
    samples.paragraph("We are pleased to offer you the position of baker."),
    samples.paragraph("Kind regards, Sam"),
)
AGREEMENT = samples.document(
    samples.paragraph("Service agreement"),
    samples.table([["Party", "Role"], ["Example Ltd", "Supplier"]]),
    samples.paragraph("Signatures", new_page=True),
)
CERTIFICATE = samples.document(
    samples.paragraph("Certificate of attendance"),
    samples.picture(1),
    samples.paragraph("Awarded to Robin Sample"),
    pictures=[samples.png(*PHOTO)],
)
INVOICE = samples.document(
    samples.paragraph("Invoice 2026-014"),
    samples.table([["Item", "Amount"], ["Flour", "12.50"], ["Total", "12.50"]]),
)
REPORT = samples.document(
    samples.paragraph("Yearly report"),
    samples.picture(1),
    samples.paragraph("Sales", new_page=True),
    samples.picture(2),
    samples.paragraph("Outlook", new_page=True),
    pictures=[samples.png(*PHOTO), samples.png(300, 200)],
)
# The text of each page and the size of each picture, as they must come out.
EXPECTED = {
    "letter": (
        LETTER,
        [
            (
                "Dear Alex Example, We are pleased to offer you the position "
                "of baker. Kind regards, Sam"
            )
        ],
        [],
    ),
    "agreement": (
        AGREEMENT,
        ["Service agreement Party Role Example Ltd Supplier", "Signatures"],
        [],
    ),
    "certificate": (
        CERTIFICATE,
        ["Certificate of attendance Awarded to Robin Sample"],
        [[400, 300]],
    ),
    "invoice": (
        INVOICE,
        ["Invoice 2026-014 Item Amount Flour 12.50 Total 12.50"],
        [],
    ),
    "report": (
        REPORT,
        ["Yearly report", "Sales", "Outlook"],
        [[400, 300], [300, 200]],
    ),
}
FONTS = {
    "Calibri": "Carlito",
    "Cambria": "Caladea",
    "Arial": "LiberationSans",
    "Times New Roman": "LiberationSerif",
    "Courier New": "LiberationMono",
    "Aptos": "Carlito",
    "Aptos Display": "Carlito",
    "Segoe UI": "NotoSans",
    "Verdana": "NotoSans",
    "Tahoma": "NotoSans",
}
LANGUAGES = {
    "Polish": ("Zażółć gęślą jaźń", "Carlito"),
    "Greek": ("Καλημέρα κόσμε", "Carlito"),
    "Russian": ("Съешь ещё этих булок", "Carlito"),
    "Arabic": ("مرحبا بالعالم", "Arabic"),
    "Hebrew": ("שלום עולם", "LiberationSans"),
    "Hindi": ("नमस्ते दुनिया", "NotoSansDevanagari"),
    "Thai": ("สวัสดีชาวโลก", "NotoSansThai"),
    "Japanese": ("こんにちは世界", "NotoSansCJK"),
    "Chinese": ("你好世界", "NotoSansCJK"),
    "Korean": ("안녕하세요 세계", "NotoSansCJK"),
    "emoji": ("Party 🎉 done", "NotoColorEmoji"),
}


def _convert(*documents: bytes) -> list[dict[str, object]]:
    """Converts documents on one real converter.

    Returns:
        What came back for each.
    """
    with containers.Converter(containers.REAL_IMAGE) as converter:
        results = converter.results(
            [steps.accept(), *map(steps.document, documents)], seconds=300
        )
        assert converter.restarts() == 0, converter.logs()
    return results[1:]


def _described(result: dict[str, object]) -> dict[str, list[object]]:
    assert result["answer"] == "done", result
    described = result["described"]
    assert isinstance(described, dict)
    return described


def test_text_pages_and_pictures() -> None:
    """Five invented documents, compared with the stored expectations."""
    results = _convert(*(sample for sample, _, _ in EXPECTED.values()))
    for (name, (_, pages, pictures)), result in zip(
        EXPECTED.items(), results, strict=True
    ):
        described = _described(result)
        assert described["pages"] == pages, name
        assert described["pictures"] == pictures, name


def _relisted_in_utf_16(data: bytes) -> bytes:
    """Writes the document's own relationship list in UTF-16.

    Returns:
        The changed package.
    """
    packed = io.BytesIO()
    with (
        zipfile.ZipFile(io.BytesIO(data)) as source,
        zipfile.ZipFile(packed, "w") as target,
    ):
        for name in source.namelist():
            content = source.read(name)
            if name == "word/_rels/document.xml.rels":
                content = content.decode().encode("utf-16")
            target.writestr(name, content)
    return packed.getvalue()


def test_a_picture_listed_in_utf_16_is_drawn() -> None:
    """The other encoding that uploads accept."""
    (result,) = _convert(_relisted_in_utf_16(CERTIFICATE))

    assert _described(result)["pictures"] == [list(PHOTO)]


def test_equations_and_charts() -> None:
    """What the writer draws with another part of LibreOffice is there."""
    equations = samples.document(
        samples.paragraph("The payment"),
        samples.equation("P=", "rate", "months"),
        samples.sentence("In a line: ", "a+b=c", " and words after it."),
    )
    chart = samples.document(
        samples.paragraph("A chart"),
        samples.chart(),
        chart_data=(["North", "South"], ["3", "5"]),
    )

    results = _convert(equations, chart)

    assert [_described(result)["pages"] for result in results] == [
        ["The payment P= rate months In a line: a+b=c and words after it."],
        # The names of the columns, then the value axis up to the data.
        ["A chart North South 0 1 2 3 4 5 6"],
    ]


def test_fonts() -> None:
    """Each font that Word offers is replaced by the one chosen for it."""
    results = _convert(
        *(
            samples.document(samples.paragraph("Plain words", font=font))
            for font in FONTS
        )
    )
    used = {
        font: _described(result)["fonts"]
        for font, result in zip(FONTS, results, strict=True)
    }
    assert used == {font: [stand_in] for font, stand_in in FONTS.items()}


def test_languages() -> None:
    """Each language is drawn with a font that has its letters."""
    results = _convert(
        *(
            samples.document(samples.paragraph(text, font="Calibri"))
            for text, _ in LANGUAGES.values()
        )
    )
    for (language, (text, font)), result in zip(
        LANGUAGES.items(), results, strict=True
    ):
        described = _described(result)
        assert any(font in str(used) for used in described["fonts"]), (
            language,
            described,
        )
        assert pdf_reading.letters(
            str(described["pages"][0])
        ) == pdf_reading.letters(text), (
            language,
            described,
        )


def test_plain_text_and_web_pages_are_refused() -> None:
    """Only a Word document is read."""
    results = _convert(
        b"Just some words.\n",
        b"<!DOCTYPE html><html><body><p>Hello</p></body></html>",
        LETTER,
    )
    assert [result["answer"] for result in results] == [
        "failed",
        "failed",
        "done",
    ]


def _pictures_document() -> bytes:
    """Holds three large pictures of noise, about 8 MB.

    Returns:
        The document.
    """
    pictures = [
        samples.png(1000 + extra, 900, noisy=True) for extra in range(3)
    ]
    return samples.document(
        *(samples.picture(number) for number in (1, 2, 3)), pictures=pictures
    )


def _with_memory(memory: str, data: bytes) -> dict[str, object]:
    with containers.Converter(containers.REAL_IMAGE, memory) as converter:
        return converter.results([steps.accept(), steps.document(data)])[1]


def test_low_memory_never_loses_a_picture() -> None:
    """With less and less memory: every picture, or a failure."""
    data = _pictures_document()
    memories = ("1g", "300m", "200m", "170m", "150m", "130m", "110m", "90m")
    results = {memory: _with_memory(memory, data) for memory in memories}
    complete = [
        memory
        for memory, result in results.items()
        if result["answer"] == "done"
    ]
    for memory in complete:
        assert len(_described(results[memory])["pictures"]) == 3, memory
    assert "1g" in complete
    assert len(complete) < len(memories)


def test_largest_picture_is_complete_or_fails() -> None:
    """A picture of 144 megapixels is in the PDF, or there is no PDF."""
    data = samples.document(
        samples.picture(1), pictures=[samples.png(12_000, 12_000)]
    )
    large, after = _convert(data, LETTER)
    if large["answer"] == "done":
        assert len(_described(large)["pictures"]) == 1
    assert after["answer"] == "done"


def test_very_long_document_fails_in_time() -> None:
    """150,000 paragraphs pass the time limit, and the next one works."""
    data = samples.document(*itertools.repeat(samples.paragraph("a"), 150_000))
    long, after = _convert(data, LETTER)
    assert long["answer"] == "failed"
    assert steps.number(long, "seconds") < 25
    assert after["answer"] == "done"


def _polls(
    converter: containers.Converter,
    app: futures.Future[list[dict[str, object]]],
    seconds: float,
) -> Iterator[bool]:
    """Looks now and then for the mark that the app's side leaves.

    Yields:
        Whether the mark is there.
    """
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline and not app.done():
        done = containers.run(
            "exec", converter.name, "test", "-e", "/run/converter/announced"
        )
        yield done.returncode == 0
        time.sleep(2)


def _left(converter: containers.Converter) -> Sequence[str]:
    """Lists what lies in the writable places, and which processes there are.

    Returns:
        The paths, then the numbers of processes beside the service and this
        command.
    """
    return converter.inside(
        "python3",
        "-c",
        "import os, pathlib\n"
        "for place in ('/tmp', '/var/tmp', '/dev/shm', '/dev/mqueue',"
        " '/run/lock'):\n"
        "    if os.path.isdir(place):\n"
        "        print(*pathlib.Path(place).iterdir(), sep='\\n')\n"
        "print(*(p for p in os.listdir('/proc') if p.isdigit()"
        " and int(p) not in (1, os.getpid())), sep='\\n')",
    ).split()


def test_two_hundred_documents_leave_nothing_behind() -> None:
    """Looked at while the connection that sent them is still open."""
    batch = [steps.document(sample) for sample, _, _ in EXPECTED.values()]
    plan: list[dict[str, object]] = [
        steps.accept(),
        *(batch * 40),
        {"op": "announce"},
        steps.sleep(20),
    ]
    with (
        containers.Converter(containers.REAL_IMAGE) as converter,
        futures.ThreadPoolExecutor() as pool,
    ):
        app = pool.submit(converter.results, plan, 500)
        # Without the mark, say why: what the service wrote and how the app
        # ended.
        assert any(_polls(converter, app, 450)), (
            converter.logs(),
            app.exception(timeout=60),
        )
        assert _left(converter) == []
        results = app.result()
        assert converter.restarts() == 0
    answers = [result["answer"] for result in results[1:201]]
    assert answers == ["done"] * 200


def test_picture_and_pdf() -> None:
    """The same real converter exports a bounded PNG then another PDF."""
    document = samples.document(
        samples.paragraph("First page"),
        samples.picture(1),
        samples.paragraph("Second page", new_page=True),
        '<w:sectPr><w:pgSz w:w="12240" w:h="15840"/></w:sectPr>',
        pictures=[samples.png(*PHOTO)],
    )
    with containers.Converter(containers.REAL_IMAGE) as converter:
        _, picture, pdf = converter.results(
            [
                steps.accept(),
                {**steps.document(document), "picture": True},
                steps.document(document),
            ]
        )
    assert picture["answer"] == "picture" and picture["ready"]
    assert 0 < steps.number(picture, "length") <= 128 * 1024
    header = str(picture["text"]).encode("latin-1")
    assert header.startswith(b"\x89PNG\r\n\x1a\n")
    assert struct.unpack_from(">II2B", header, 16) == (396, 512, 8, 2)
    assert _described(pdf)["pages"] == ["First page", "Second page"]
