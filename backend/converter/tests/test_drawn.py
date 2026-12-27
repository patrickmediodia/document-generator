"""Looks at what LibreOffice draws of boxes, symbols and filled answers."""

import itertools

import containers
import documents
import filled
import pdf_reading
import pytest
import samples
import steps

from app.word.filling import order
from app.word.filling import package

# The codes of the ticked and the unticked box, as Word offers them.
BOXES = {
    "Wingdings": ("00FE", "00A8"),
    "Wingdings 2": ("0052", "00A3"),
    "MS Gothic": ("2612", "2610"),
    "Segoe UI Symbol": ("2612", "2610"),
}
SYMBOL_FONTS = ("Wingdings", "Wingdings 2")
# Words whose letters Calibri's stand-in lacks.
WORDS = {
    "Hindi": "धन्यवाद",
    "Khmer": "អរគុណ",
    "Bengali": "ধন্যবাদ",
    "Tamil": "நன்றி",
    "Amharic": "አመሰግናለሁ",
    "Georgian": "გმადლობთ",
    "Thai": "สวัสดีชาวโลก",
}
LINES = [
    "Paid: \u2610 Yes  \u2611 No",
    "\u2611 yes \u2610 no",
    *(f"{word} {mark}" for word in WORDS.values() for mark in "👍☎"),
]
HINDI = WORDS["Hindi"]
# Pages whose lines took each other's letters.
PAGES = {
    "Hindi": [
        LINES[0],
        f"{HINDI} 👍",
        HINDI,
        LINES[1],
        f"{HINDI} ☎",
    ],
    "English": ["\u2611 Rental agreement", LINES[0]],
    "Korean": ["임차인은 매월 임대료를 지불합니다.", "\u2714 감사합니다"],
    "Chinese": ["\u2610 是  \u2611 否", "\u2612 是"],
    # Both sentences end in the same sign.
    "Hindi and Punjabi": [
        "किरायेदार किराया देता है।",
        "ਕਿਰਾਏਦਾਰ ਕਿਰਾਇਆ ਦਿੰਦਾ ਹੈ।",
    ],
    "three fonts": [f"😀 {HINDI}   \u2610 {HINDI}"],
}
CALIBRI = (
    '<w:rPr><w:rFonts w:ascii="Calibri" w:eastAsia="Calibri" '
    'w:hAnsi="Calibri" w:cs="Calibri"/></w:rPr>'
)


def _box(font: str, *, ticked: bool, marked: bool = False) -> bytes:
    """Builds a template with one check box, written as Word writes it.

    Args:
        font: The font of its symbols.
        ticked: Whether it is ticked.
        marked: Whether a symbol of Wingdings is marked as East Asian, as in a
            document that the app has filled.

    Returns:
        The file.
    """
    codes = BOXES[font]
    code = codes[0] if ticked else codes[1]
    if font in SYMBOL_FONTS:
        fonts = f'w:ascii="{font}" w:hAnsi="{font}"'
        fonts += ' w:hint="eastAsia"' if marked else ""
        shown = f'<w:sym w:font="{font}" w:char="F0{code[2:]}"/>'
    else:
        fonts = (
            f'w:ascii="{font}" w:eastAsia="{font}" w:hAnsi="{font}" '
            'w:hint="eastAsia"'
        )
        shown = f"<w:t>{chr(int(code, 16))}</w:t>"
    states = "".join(
        f'<w14:{state} w14:val="{value}" w14:font="{font}"/>'
        for state, value in zip(
            ("checkedState", "uncheckedState"), codes, strict=True
        )
    )
    control = documents.control(
        f'<w14:checkbox><w14:checked w14:val="{int(ticked)}"/>{states}'
        "</w14:checkbox>",
        content=f"<w:r><w:rPr><w:rFonts {fonts}/></w:rPr>{shown}</w:r>",
        tag="a",
    )
    return documents.docx(f"<w:p>{control}</w:p>")


def _copy(template: bytes) -> bytes:
    """Makes the copy for a PDF of a template without fields.

    Returns:
        The file.
    """
    nothing = order.Order(values={}, kinds={}, dates=[], for_pdf=True)
    return package.fill(template, nothing)


def _answered(answer: str) -> bytes:
    """Fills a text field with an answer, as the app does.

    Returns:
        The filled file.
    """
    control = documents.control(
        documents.TEXT, content=f"<w:r>{CALIBRI}<w:t>x</w:t></w:r>", tag="a"
    )
    template = documents.docx(f"<w:p>{control}</w:p>")
    return filled.fill(template, {"name:a": answer}, for_pdf=True)


def _look(files: list[bytes]) -> list[dict[str, object]]:
    """Converts files on one real converter, and looks at their PDFs.

    Returns:
        The only page of each.
    """
    with containers.Converter(containers.REAL_IMAGE) as converter:
        results = converter.results(
            [steps.accept(), *map(steps.looked_at, files)], seconds=300
        )
        assert converter.restarts() == 0, converter.logs()
    pages = []
    for result in results[1:]:
        assert result["answer"] == "done", result
        looked = result["looked"]
        assert isinstance(looked, list)
        (page,) = looked
        pages.append(page)
    return pages


def test_boxes_are_drawn() -> None:
    """Each box shows its state, whether or not the answer changed it."""
    states = (False, True)
    cases = list(itertools.product(BOXES, states, states))
    marked = list(itertools.product(SYMBOL_FONTS, states))

    pages = _look(
        [
            filled.fill(
                _box(font, ticked=before), {"name:a": answer}, for_pdf=True
            )
            for font, before, answer in cases
        ]
        + [
            _copy(_box(font, ticked=ticked, marked=True))
            for font, ticked in marked
        ]
    )

    seen = dict(zip(cases, pages[: len(cases)], strict=True))
    assert all(page["inked"] for page in seen.values())
    picture = {case: page["digest"] for case, page in seen.items()}
    # A box that the answer leaves alone is drawn from the template as it is.
    untouched = {
        (font, state): picture[font, state, state]
        for font, state in itertools.product(BOXES, (False, True))
    }
    assert all(
        untouched[font, False] != untouched[font, True] for font in BOXES
    )
    wrong = [
        (font, before, answer)
        for font, before, answer in cases
        if picture[font, before, answer] != untouched[font, answer]
    ]
    assert not wrong
    again = [page["digest"] for page in pages[len(cases) :]]
    assert again == [untouched[case] for case in marked]


def _overlap(first: list[float], second: list[float]) -> bool:
    """Tells whether two words lie on each other, and not only touch.

    Returns:
        True if they do.
    """
    # The box of an emoji reaches into the line above, but not below its own.
    height = min(first[3] - first[1], second[3] - second[1])
    if abs(first[3] - second[3]) > height / 2:
        return False
    # With room for the rounding of the words' places.
    return min(first[2], second[2]) - max(first[0], second[0]) > 1


def _faults(line: str, page: dict[str, object]) -> list[str]:
    """Lists what keeps a line from being drawn whole.

    Returns:
        A word for each fault: missing letters, a word of which nothing is
        drawn, or words that lie on each other.
    """
    words = page["words"]
    assert isinstance(words, list)
    faults = [word["text"] for word in words if not word["inked"]]
    text = "".join(word["text"] for word in words)
    if pdf_reading.letters(text) != pdf_reading.letters(line):
        faults.append(f"text {text!r}")
    faults.extend(
        "overlap of {text!r}".format_map(first)
        for first, second in itertools.combinations(words, 2)
        if _overlap(first["box"], second["box"])
    )
    return faults


@pytest.mark.parametrize("source", ["template", "answer"])
def test_lines_with_emoji_are_drawn_whole(source: str) -> None:
    """Every character is there, in a place of its own."""
    files = [
        _copy(samples.document(samples.paragraph(line, font="Calibri")))
        if source == "template"
        else _answered(line)
        for line in LINES
    ]

    pages = _look(files)

    faults = {
        line: _faults(line, page)
        for line, page in zip(LINES, pages, strict=True)
    }
    assert not {line: found for line, found in faults.items() if found}


def test_lines_leave_each_other_whole() -> None:
    """The lines of one page do not take each other's letters."""
    files = [
        _copy(
            samples.document(
                *(samples.paragraph(line, font="Calibri") for line in lines)
            )
        )
        for lines in PAGES.values()
    ]

    pages = _look(files)

    faults = {
        name: _faults("".join(lines), page)
        for (name, lines), page in zip(PAGES.items(), pages, strict=True)
    }
    assert not {name: found for name, found in faults.items() if found}
