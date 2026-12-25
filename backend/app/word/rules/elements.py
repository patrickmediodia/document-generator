"""Names the elements that matter to fields, grouped by what they mean."""

from app.word import markup


def _all(namespace: str, names: str) -> frozenset[str]:
    return frozenset(namespace + name for name in names.split())


MATH = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
PARAGRAPH = f"{markup.WORD}p"
TEXT_BOX = f"{markup.WORD}txbxContent"
RUNS = frozenset([f"{markup.WORD}r", f"{MATH}r"])

# Word saves some content in several forms, of which a reader sees one.
ALTERNATIVES = f"{markup.COMPATIBILITY}AlternateContent"
FALLBACK = f"{markup.COMPATIBILITY}Fallback"
BRANCHES = frozenset([f"{markup.COMPATIBILITY}Choice", FALLBACK])

# What a field is made of.
SIMPLE_FIELD = f"{markup.WORD}fldSimple"
FIELD_MARK = f"{markup.WORD}fldChar"
CODE = f"{markup.WORD}instrText"
DELETED_CODE = f"{markup.WORD}delInstrText"
FIELD = frozenset([SIMPLE_FIELD, FIELD_MARK, CODE, DELETED_CODE])
# The data a field keeps beside its mark, which is no part of its code.
STORED_TEXT = f"{markup.WORD}fldData"
FIELD_DATA = frozenset([STORED_TEXT, f"{markup.WORD}ffData"])

TEXT = _all(markup.WORD, "t delText") | {f"{MATH}t"}
SPACES = _all(markup.WORD, "tab ptab br cr")
# Their letters are read, so they need no other judging.
LETTERED = TEXT | {CODE, DELETED_CODE}
# Handled where they are met, so the walk does not go into them again. A simple
# field's content is its result, which is walked as a story of its own.
READ_WHOLE = frozenset([SIMPLE_FIELD, CODE, DELETED_CODE])

# A field begins and ends inside one of these.
STORIES = _all(markup.WORD, "hdr ftr footnote endnote comment docPartBody") | {
    TEXT_BOX
}
# The elements, besides math, that Word writes around fields.
AROUND_FIELDS = (
    STORIES
    | BRANCHES
    | {ALTERNATIVES, SIMPLE_FIELD}
    | _all(
        markup.WORD,
        """
        document body p r tbl tr tc sdt sdtContent hyperlink smartTag customXml
        ins del moveFrom moveTo dir bdo ruby rt rubyBase footnotes endnotes
        comments glossaryDocument docParts docPart
        """,
    )
)

# What a field's code can hold: elements that hold more of it, what is read, and
# markers that hold nothing a reader sees. Content controls are left out,
# because Word can replace their text with data kept elsewhere. Anything that is
# not listed refuses the document.
CODE_CONTAINERS = (
    BRANCHES
    | {ALTERNATIVES, SIMPLE_FIELD}
    | _all(
        markup.WORD,
        """
        p r tbl tr tc hyperlink smartTag customXml ins del moveFrom moveTo dir
        bdo
        """,
    )
    | _all(MATH, "oMathPara oMath r")
)
MARKERS = _all(
    markup.WORD,
    """
    tblGrid gridCol bookmarkStart bookmarkEnd proofErr permStart permEnd
    commentRangeStart commentRangeEnd commentReference lastRenderedPageBreak
    moveFromRangeStart moveFromRangeEnd moveToRangeStart moveToRangeEnd
    customXmlInsRangeStart customXmlInsRangeEnd customXmlDelRangeStart
    customXmlDelRangeEnd customXmlMoveFromRangeStart customXmlMoveFromRangeEnd
    customXmlMoveToRangeStart customXmlMoveToRangeEnd
    """,
)
ALLOWED_IN_CODE = CODE_CONTAINERS | FIELD | TEXT | SPACES | MARKERS
# The settings of what is allowed in a code, which hold nothing a reader sees.
SETTINGS_IN_CODE = (
    FIELD_DATA
    | _all(
        markup.WORD, "pPr rPr tblPr tblPrEx trPr tcPr smartTagPr customXmlPr"
    )
    | _all(MATH, "oMathParaPr rPr")
)
