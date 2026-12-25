"""Builds the documents that the damage test starts from."""

import documents

_PROMPT = "Choose"
_LIST = documents.choices("dropDownList", (_PROMPT, "none"), ("One", "1"))
_SHORT_LIST = documents.choices("dropDownList", ("One", "1"))


def _block(kind: str = "", tag: str = "", text: str = "shown") -> str:
    return documents.control(kind, documents.paragraph(text), tag=tag)


def _cell(content: str) -> str:
    return f"<w:tc>{content}</w:tc>"


def _boxes() -> str:
    """Holds every kind of box.

    Returns:
        The body.
    """
    inline = "".join(
        (
            documents.control(documents.TEXT, tag="name", title="Name"),
            documents.control(documents.DATE, tag="day"),
            documents.control(
                _LIST + "<w:showingPlcHdr/>",
                documents.paragraph_run(_PROMPT),
                tag="list",
            ),
            documents.control(
                _SHORT_LIST, documents.paragraph_run("One"), tag="list"
            ),
            documents.control(
                documents.choices("comboBox", ("Two", "2")), tag="combination"
            ),
            documents.control(documents.CHECKBOX, tag="tick"),
            documents.control(documents.TEXT),
            documents.control(
                documents.CHECKBOX, lock="contentLocked", tag="tick"
            ),
            documents.control("<w:picture/>", tag="picture"),
        )
    )
    return "".join(
        (
            f"<w:p>{inline}</w:p>",
            _block(tag="rich"),
            _block(tag="note", text="{{who}}"),
            _block(tag="mixed", text="{{who}} and {{a}}"),
            _block("<w:group/>", text="{{who}}"),
            _block("<w:docPartObj/>", text="{{a}}"),
            _block("<w15:repeatingSection/>", tag="rows"),
            documents.control(
                "",
                documents.paragraph("one") + documents.paragraph("two"),
                tag="long",
            ),
        )
    )


def _markers() -> str:
    split = documents.paragraph("Dear {", "{who", "}} of {{ pl", "ace }}")
    broken = "<w:p><w:r><w:t>{{a</w:t><w:tab/><w:t>b}} {{c}}</w:t></w:r></w:p>"
    mark = '<w:bookmarkStart w:id="1" w:name="here"/>'
    twice = documents.paragraph_run("{{a}}{{a}}")
    return split + broken + f"<w:p>{mark}{twice}</w:p>"


def _character(kind: str) -> str:
    return f'<w:r><w:fldChar w:fldCharType="{kind}"/></w:r>'


def _fields() -> str:
    def field(instruction: str, result: str) -> str:
        return (
            _character("begin")
            + f"<w:r><w:instrText>{instruction}</w:instrText></w:r>"
            + _character("separate")
            + result
            + _character("end")
        )

    link = field(
        ' HYPERLINK "https://example.com" ', documents.paragraph_run("{{site}}")
    )
    number = field(" PAGE ", documents.control(documents.TEXT, tag="number"))
    day = documents.paragraph_run("{{day}}")
    simple = f'<w:fldSimple w:instr=" DATE ">{day}</w:fldSimple>'
    return f"<w:p>{link}{number}{simple}</w:p>"


def _changes() -> str:
    def change(kind: str, content: str) -> str:
        return (
            f'<w:{kind} w:id="2" w:author="A" w:date="2000-01-01T00:00:00Z">'
            f"{content}</w:{kind}>"
        )

    removed = change("del", "<w:r><w:delText>{{gone}}</w:delText></w:r>")
    moved = documents.paragraph_run("{{moved}}")
    added = change("ins", documents.control(documents.TEXT, tag="added"))
    moved_from = change("moveFrom", moved)
    moved_to = change("moveTo", moved)
    return f"<w:p>{removed}{added}{moved_from}{moved_to}</w:p>"


def _table() -> str:
    cell = _cell(documents.paragraph("{{item}}"))
    row_control = documents.control("", f"<w:tr>{cell}</w:tr>", tag="row")
    cell_control = documents.control(
        documents.TEXT, _cell("<w:p/>"), tag="cell"
    )
    nested = _cell(
        documents.control(documents.DATE, documents.paragraph("day"), tag="day")
        + f"<w:tbl><w:tr>{cell}</w:tr></w:tbl><w:p/>"
    )
    return f"<w:tbl><w:tr>{cell_control}{nested}</w:tr>{row_control}</w:tbl>"


def _text_box() -> str:
    """Holds a text box in its two saved forms.

    Returns:
        The body.
    """
    inside = (
        "<w:txbxContent>"
        + documents.paragraph("{{who}}")
        + _block(documents.DATE, tag="day")
        + _block(documents.CHECKBOX, tag="tick")
        + _block(documents.TEXT)
        + "</w:txbxContent>"
    )
    return (
        "<w:p><w:r><mc:AlternateContent>"
        f'<mc:Choice Requires="w14"><w:drawing>{inside}</w:drawing></mc:Choice>'
        f"<mc:Fallback><w:pict>{inside}</w:pict></mc:Fallback>"
        "</mc:AlternateContent></w:r></w:p>"
    )


def _other_parts() -> bytes:
    """Puts fields in every part that can hold them.

    Returns:
        The file.
    """
    parts: dict[str, str | bytes] = {}
    links: list[tuple[str, str]] = []
    for kind, root, name in (
        ("header", "hdr", "header1.xml"),
        ("footer", "ftr", "footer1.xml"),
        ("footnotes", "footnotes", "footnotes.xml"),
        ("endnotes", "endnotes", "endnotes.xml"),
    ):
        content = documents.paragraph("{{who}}") + _block(
            documents.TEXT, tag=kind
        )
        parts[f"word/{name}"] = documents.part(root, content)
        links.append((kind, name))
    return documents.docx(
        documents.paragraph("{{a}}"), parts=parts, links=tuple(links)
    )


SAMPLES: tuple[bytes, ...] = (
    *(
        documents.docx(body())
        for body in (_boxes, _markers, _fields, _changes, _table, _text_box)
    ),
    _other_parts(),
)
