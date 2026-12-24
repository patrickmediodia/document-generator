"""Names the elements that matter to fields, grouped by what they mean."""

from app.word import markup

_MATH = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
_ALTERNATE = f"{markup.COMPATIBILITY}AlternateContent"
_CHOICE = f"{markup.COMPATIBILITY}Choice"
_FALLBACK = f"{markup.COMPATIBILITY}Fallback"

_SIMPLE = f"{markup.WORD}fldSimple"
_CHARACTER = f"{markup.WORD}fldChar"
_INSTRUCTION = f"{markup.WORD}instrText"
_DELETED_INSTRUCTION = f"{markup.WORD}delInstrText"
_FIELD_NAMES = ("fldSimple", "fldChar", "instrText", "delInstrText")
_FIELD_ELEMENTS = frozenset(markup.WORD + name for name in _FIELD_NAMES)
_TEXT = frozenset([f"{markup.WORD}t", f"{markup.WORD}delText", f"{_MATH}t"])
_SPACES = frozenset(markup.WORD + name for name in ("tab", "ptab", "br", "cr"))

_TEXT_BOX = f"{markup.WORD}txbxContent"
# A field begins and ends inside one of these.
_STORIES = frozenset(
    [
        _TEXT_BOX,
        *(
            markup.WORD + name
            for name in (
                "hdr",
                "ftr",
                "footnote",
                "endnote",
                "comment",
                "docPartBody",
            )
        ),
    ]
)
# The elements, besides math, that Word writes around fields.
_AROUND_FIELDS = _STORIES | frozenset(
    [
        _ALTERNATE,
        _CHOICE,
        _FALLBACK,
        _SIMPLE,
        *(
            markup.WORD + name
            for name in (
                "document",
                "body",
                "p",
                "r",
                "tbl",
                "tr",
                "tc",
                "sdt",
                "sdtContent",
                "hyperlink",
                "smartTag",
                "customXml",
                "ins",
                "del",
                "moveFrom",
                "moveTo",
                "dir",
                "bdo",
                "ruby",
                "rt",
                "rubyBase",
                "footnotes",
                "endnotes",
                "comments",
                "glossaryDocument",
                "docParts",
                "docPart",
            )
        ),
    ]
)
# The list of what a field's code can hold, in three parts: what is walked into,
# what is read, and markers that hold nothing a reader sees. Anything else is
# refused there, as are letters outside what is read. Content controls are not
# listed, because Word can replace their text with data kept elsewhere.
_CONTAINERS = frozenset(
    [
        _ALTERNATE,
        _CHOICE,
        _FALLBACK,
        _SIMPLE,
        *(
            markup.WORD + name
            for name in (
                "p",
                "r",
                "tbl",
                "tr",
                "tc",
                "hyperlink",
                "smartTag",
                "customXml",
                "ins",
                "del",
                "moveFrom",
                "moveTo",
                "dir",
                "bdo",
            )
        ),
        *(_MATH + name for name in ("oMathPara", "oMath", "r")),
    ]
)
_PIECES = _FIELD_ELEMENTS | _TEXT | _SPACES
# Their letters are read, so they need no other judging.
_LETTERED = _TEXT | {_INSTRUCTION, _DELETED_INSTRUCTION}
_MARKERS = frozenset(
    markup.WORD + name
    for name in (
        "tblGrid",
        "gridCol",
        "bookmarkStart",
        "bookmarkEnd",
        "proofErr",
        "permStart",
        "permEnd",
        "commentRangeStart",
        "commentRangeEnd",
        "commentReference",
        "lastRenderedPageBreak",
        "moveFromRangeStart",
        "moveFromRangeEnd",
        "moveToRangeStart",
        "moveToRangeEnd",
        "customXmlInsRangeStart",
        "customXmlInsRangeEnd",
        "customXmlDelRangeStart",
        "customXmlDelRangeEnd",
        "customXmlMoveFromRangeStart",
        "customXmlMoveFromRangeEnd",
        "customXmlMoveToRangeStart",
        "customXmlMoveToRangeEnd",
    )
)
_LISTED = _CONTAINERS | _PIECES | _MARKERS
_RUNS = frozenset([f"{markup.WORD}r", f"{_MATH}r"])
# The data a field keeps beside its mark, which is no part of its code.
_FIELD_DATA = frozenset([f"{markup.WORD}fldData", f"{markup.WORD}ffData"])
# The settings a code's containers can have. They and the field's data are not
# walked, and hold nothing a reader sees.
_SETTINGS = _FIELD_DATA | frozenset(
    [
        *(
            markup.WORD + name
            for name in (
                "pPr",
                "rPr",
                "tblPr",
                "tblPrEx",
                "trPr",
                "tcPr",
                "smartTagPr",
                "customXmlPr",
            )
        ),
        *(_MATH + name for name in ("oMathParaPr", "rPr")),
    ]
)
