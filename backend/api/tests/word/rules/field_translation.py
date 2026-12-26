"""Writes a random document in the model's form and as Word XML.

In the model's form a tracked change is one choice, `either` its content or
nothing. In XML it can be several elements next to each other, which the app
must see as one.
"""

from collections.abc import Sequence
import dataclasses
import itertools
from xml.sax import saxutils

import documents
import field_documents as docs


def to_model(nodes: Sequence[docs.Node]) -> str:
    """Writes a document as a line for the model, in postfix order.

    Returns:
        The line.
    """
    words = [_word(node) for node in nodes]
    if not words:
        return "nothing"
    return " ".join([words[0], *(f"{word} both" for word in words[1:])])


def _numbers(text: str) -> str:
    return ",".join(str(ord(char)) for char in text) if text else "nothing"


def _word(node: docs.Node) -> str:
    match node:
        case docs.Change():
            return f"{to_model(node.content)} nothing either"
        case docs.Replacement():
            return to_model((node.first, node.second))
        case docs.Parted():
            return to_model((node.first, node.between, node.second))
        case docs.Branches():
            other = to_model(node.fallback or ())
            return f"{to_model(node.choice)} {other} either"
        case docs.Simple():
            code = _numbers(node.instruction)
            return f"begin {code} both separate both finish both"
        case docs.Mark():
            return _mark_word(node)


def _mark_word(node: docs.Mark) -> str:
    match node:
        case docs.Mark(kind="char"):
            return _numbers(node.value)
        case docs.Mark(kind="break"):
            return "space"
        case docs.Mark(kind="object"):
            return "text"
        case docs.Mark(kind="equation"):
            return "nothing"
        case docs.Mark(kind="space", value=value) if value:
            return f"~{_numbers(value)}"
        case docs.Mark():
            return node.kind


def has_choice(nodes: Sequence[docs.Node]) -> bool:
    """Checks whether a document has more than one version.

    Returns:
        True if it does.
    """
    for node in nodes:
        if isinstance(node, docs.Replacement | docs.Parted) and has_choice(
            (node.first, node.second)
        ):
            return True
        if (
            isinstance(node, docs.Change)
            and to_model(node.content) != "nothing"
        ):
            return True
        if isinstance(node, docs.Branches) and to_model(
            node.choice
        ) != to_model(node.fallback or ()):
            return True
    return False


@dataclasses.dataclass(frozen=True)
class _Key:
    """What Word compares to see that two elements are one change."""

    tag: str
    author: str
    date: str

    def attributes(self) -> str:
        return f'w:id="1" w:author="{self.author}" w:date="{self.date}"'


@dataclasses.dataclass
class _Paragraph:
    content: str = ""
    # The changes that its end stands in.
    mark: tuple[_Key, ...] = ()

    def xml(self) -> str:
        marks = "".join(
            f"<w:{key.tag} {key.attributes()}/>" for key in self.mark
        )
        properties = f"<w:pPr><w:rPr>{marks}</w:rPr></w:pPr>" if marks else ""
        return f"<w:p>{properties}{self.content}</w:p>"


def _equation(content: str) -> str:
    namespace = "http://schemas.openxmlformats.org/officeDocument/2006/math"
    return f'<m:oMath xmlns:m="{namespace}">{content}</m:oMath>'


# Things that a reader can see, none of them a field's mark.
_OBJECTS = (
    _equation('<m:r><w:sym w:char="F061"/></m:r>'),
    _equation("<m:r><w:noBreakHyphen/></m:r>"),
    _equation("<m:r><w:drawing/></m:r>"),
    _equation('<m:r><w:footnoteReference w:id="1"/></m:r>'),
    _equation("<m:rad><m:deg/><m:e/></m:rad>"),
    _equation("<m:d><m:e/></m:d>"),
    _equation(
        '<m:rad><m:radPr><m:ctrlPr><w:ins w:id="9" w:author="other"/>'
        "</m:ctrlPr></m:radPr></m:rad>"
    ),
    "<w:sdt><w:sdtContent/></w:sdt>",
    "<w:sdt><w:sdtContent><w:r><w:rPr/></w:r></w:sdtContent></w:sdt>",
    (
        "<w:sdt><w:sdtContent><w:r><w:lastRenderedPageBreak/></w:r>"
        "</w:sdtContent></w:sdt>"
    ),
    "<w:r><w:drawing/></w:r>",
    "<w:r><w:t>a</w:t></w:r>",
)


# Equations that show nothing. Where `{ins}` stands, the piece is part of the
# same change as the two sides.
_EMPTY = (
    "",
    "<m:r><m:t/></m:r>",
    "<m:r><w:rPr/></m:r>",
    "<w:proofErr/>",
    "<{ins}><m:r><m:t/></m:r></{end}>",
    "<m:r><{ins}><m:t/></{end}></m:r>",
    "<{ins}><m:r><m:t> </m:t></m:r></{end}>",
    "<{ins}><m:e/></{end}>",
)


def _empty_equation(form: int, key: _Key) -> str:
    """Writes an equation that shows nothing, perhaps itself part of a change.

    Returns:
        The XML.
    """
    ins, end = f"w:{key.tag} {key.attributes()}", f"w:{key.tag}"
    written = _equation(_EMPTY[form].format(ins=ins, end=end))
    # An odd form stands in the change as a whole.
    return f"<{ins}>{written}</{end}>" if form % 2 else written


def _run(node: docs.Mark, removed: bool) -> str:
    if node.kind in ("begin", "separate", "finish"):
        kind = "end" if node.kind == "finish" else node.kind
        return f'<w:r><w:fldChar w:fldCharType="{kind}"/></w:r>'
    if node.kind == "char":
        tag = "delInstrText" if removed and node.form % 2 else "instrText"
        inside = f"<w:{tag}>{saxutils.escape(node.value)}</w:{tag}>"
        return f"<w:r>{inside}</w:r>"
    if node.kind == "object":
        return _OBJECTS[node.form % len(_OBJECTS)]
    tag = "delText" if removed else "t"
    if node.kind == "space" and node.value:
        return f"<w:r><w:{tag}>{node.value}</w:{tag}></w:r>"
    if node.kind == "space":
        forms = ["<w:tab/>", "<w:br/>", "<w:cr/>", f"<w:{tag}> </w:{tag}>"]
    else:
        symbol = '<w:sym w:char="41"/>'
        forms = [f"<w:{tag}>a</w:{tag}>", symbol, "<w:noBreakHyphen/>"]
    return f"<w:r>{forms[node.form % len(forms)]}</w:r>"


class _Writer:
    """Writes XML, giving each change a number that keeps it apart."""

    def __init__(self) -> None:
        self._changes = itertools.count()

    def _key(self, change: docs.Change) -> _Key:
        number = str(next(self._changes))
        if change.shares_author:
            return _Key(change.tag, "one", number)
        return _Key(change.tag, number, "same")

    def paragraphs(
        self, nodes: Sequence[docs.Node], around: tuple[_Key, ...] = ()
    ) -> list[_Paragraph]:
        """Writes content that stands in some changes.

        Returns:
            Its paragraphs. The last one has not ended.
        """
        written = [_Paragraph()]
        for node in nodes:
            self._node(node, around, written)
        return written

    def _node(
        self,
        node: docs.Node,
        around: tuple[_Key, ...],
        written: list[_Paragraph],
    ) -> None:
        match node:
            case docs.Mark(kind="break"):
                written[-1].mark = around
                written.append(_Paragraph())
            case docs.Change():
                self._change(node, self._key(node), around, written)
            case docs.Replacement():
                self._replacement(node, around, written)
            case docs.Parted():
                self._parted(node, around, written)
            case docs.Mark():
                removed = any(key.tag in ("del", "moveFrom") for key in around)
                written[-1].content += _run(node, removed)
            case docs.Simple():
                code = saxutils.quoteattr(node.instruction, {"\t": "&#9;"})
                written[-1].content += f"<w:fldSimple w:instr={code}/>"
            case docs.Branches():
                written[-1].content += self._branches(node, around)

    def _replacement(
        self,
        node: docs.Replacement,
        around: tuple[_Key, ...],
        written: list[_Paragraph],
    ) -> None:
        # Only their kinds tell the two apart.
        key = self._key(node.first)
        other = dataclasses.replace(key, tag=node.second.tag)
        self._change(node.first, key, around, written)
        self._change(node.second, other, around, written)

    def _parted(
        self,
        node: docs.Parted,
        around: tuple[_Key, ...],
        written: list[_Paragraph],
    ) -> None:
        key = self._key(node.first)
        self._change(node.first, key, around, written)
        between = node.between
        written[-1].content += (
            _empty_equation(between.form, key)
            if between.kind == "equation"
            else _run(between, removed=False)
        )
        self._change(node.second, key, around, written)

    def _change(
        self,
        change: docs.Change,
        key: _Key,
        around: tuple[_Key, ...],
        written: list[_Paragraph],
    ) -> None:
        ends = [
            0,
            *sorted(cut for cut in change.cuts if cut < len(change.content)),
            len(change.content),
        ]
        for start, end in itertools.pairwise(ends):
            piece = change.content[start:end]
            inner = self.paragraphs(piece, (*around, key))
            for index, paragraph in enumerate(inner):
                if index:
                    written.append(_Paragraph())
                if paragraph.content:
                    written[-1].content += (
                        f"<w:{key.tag} {key.attributes()}>"
                        f"{paragraph.content}</w:{key.tag}>"
                    )
                if index < len(inner) - 1:
                    written[-1].mark = paragraph.mark

    def _branches(self, node: docs.Branches, around: tuple[_Key, ...]) -> str:
        choice = self.paragraphs(node.choice, around)[0].content
        xml = f'<mc:Choice Requires="w14">{choice}</mc:Choice>'
        if node.fallback is not None:
            fallback = self.paragraphs(node.fallback, around)[0].content
            xml += f"<mc:Fallback>{fallback}</mc:Fallback>"
        return f"<mc:AlternateContent>{xml}</mc:AlternateContent>"


def to_xml(nodes: Sequence[docs.Node]) -> str:
    """Writes a document as the XML of its main part.

    Returns:
        The XML.
    """
    body = "".join(paragraph.xml() for paragraph in _Writer().paragraphs(nodes))
    return documents.part("document", f"<w:body>{body}</w:body>")
