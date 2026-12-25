"""Builds the documents that the damage test starts from."""

import documents

_PARAGRAPH = documents.paragraph
_RUN = documents.paragraph_run
_CONTROL = documents.control
_PROMPT = "Choose"
_LIST = documents.choices("dropDownList", (_PROMPT, "none"), ("One", "1"))
_SHORT_LIST = documents.choices("dropDownList", ("One", "1"))


def _block(kind: str = "", tag: str = "", text: str = "shown") -> str:
    return _CONTROL(kind, _PARAGRAPH(text), tag=tag)


def _cell(content: str) -> str:
    return f"<w:tc>{content}</w:tc>"


def _boxes() -> str:
    """Holds every kind of box.

    Returns:
        The body.
    """
    inline = "".join(
        (
            _CONTROL(documents.TEXT, tag="name", title="Name"),
            _CONTROL(documents.DATE, tag="day"),
            _CONTROL(_LIST + "<w:showingPlcHdr/>", _RUN(_PROMPT), tag="list"),
            _CONTROL(_SHORT_LIST, _RUN("One"), tag="list"),
            _CONTROL(
                documents.choices("comboBox", ("Two", "2")), tag="combination"
            ),
            _CONTROL(documents.CHECKBOX, tag="tick"),
            _CONTROL(documents.TEXT),
            _CONTROL(documents.CHECKBOX, lock="contentLocked", tag="tick"),
            _CONTROL("<w:picture/>", tag="picture"),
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
            _CONTROL("", _PARAGRAPH("one") + _PARAGRAPH("two"), tag="long"),
        )
    )


def _markers() -> str:
    split = _PARAGRAPH("Dear {", "{who", "}} of {{ pl", "ace }}")
    broken = "<w:p><w:r><w:t>{{a</w:t><w:tab/><w:t>b}} {{c}}</w:t></w:r></w:p>"
    mark = '<w:bookmarkStart w:id="1" w:name="here"/>'
    return split + broken + f"<w:p>{mark}{_RUN('{{a}}{{a}}')}</w:p>"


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

    link = field(' HYPERLINK "https://example.com" ', _RUN("{{site}}"))
    number = field(" PAGE ", _CONTROL(documents.TEXT, tag="number"))
    simple = f'<w:fldSimple w:instr=" DATE ">{_RUN("{{day}}")}</w:fldSimple>'
    return f"<w:p>{link}{number}{simple}</w:p>"


def _changes() -> str:
    def change(kind: str, content: str) -> str:
        return (
            f'<w:{kind} w:id="2" w:author="A" w:date="2000-01-01T00:00:00Z">'
            f"{content}</w:{kind}>"
        )

    removed = "<w:r><w:delText>{{gone}}</w:delText></w:r>"
    added = change("ins", _CONTROL(documents.TEXT, tag="added"))
    return (
        f"<w:p>{change('del', removed)}{added}"
        f"{change('moveFrom', _RUN('{{moved}}'))}"
        f"{change('moveTo', _RUN('{{moved}}'))}</w:p>"
    )


def _table() -> str:
    cell = _cell(_PARAGRAPH("{{item}}"))
    row_control = _CONTROL("", f"<w:tr>{cell}</w:tr>", tag="row")
    cell_control = _CONTROL(documents.TEXT, _cell("<w:p/>"), tag="cell")
    nested = _cell(
        _CONTROL(documents.DATE, _PARAGRAPH("day"), tag="day")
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
        + _PARAGRAPH("{{who}}")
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
        content = _PARAGRAPH("{{who}}") + _block(documents.TEXT, tag=kind)
        parts[f"word/{name}"] = documents.part(root, content)
        links.append((kind, name))
    return documents.docx(_PARAGRAPH("{{a}}"), parts=parts, links=tuple(links))


SAMPLES: tuple[bytes, ...] = (
    *(
        documents.docx(body())
        for body in (_boxes, _markers, _fields, _changes, _table, _text_box)
    ),
    _other_parts(),
)
