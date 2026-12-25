"""Draws random documents with fields, as trees of what a reader can see.

`field_translation` writes each tree in the model's form and as Word XML.
"""

import dataclasses

from hypothesis import strategies as st


@dataclasses.dataclass(frozen=True)
class Mark:
    """One thing Word reads.

    The kind is "begin", "separate", "finish", "char", "space", "text",
    "object", "equation" or "break", which ends a paragraph. An object is
    anything a reader can see that is no field mark, such as a symbol in an
    equation or an empty content control. An equation is one that shows nothing,
    standing between two changes. A space with a value is that blank, written as
    ordinary text. The form picks one of the ways Word can write it.
    """

    kind: str
    value: str = ""
    form: int = 0


@dataclasses.dataclass(frozen=True)
class Change:
    """A tracked change that Word shows as one.

    Word can write it as several elements next to each other: a new one starts
    before each child whose place is in `cuts`. Another change can have the
    same author, and then only the date keeps the two apart.
    """

    tag: str
    content: tuple[Node, ...]
    cuts: frozenset[int] = frozenset()
    shares_author: bool = False


@dataclasses.dataclass(frozen=True)
class Replacement:
    """Text typed over other text.

    Word records a deletion next to an insertion, with one author and date.
    They are still two changes, each accepted or rejected on its own.
    """

    first: Change
    second: Change


@dataclasses.dataclass(frozen=True)
class Parted:
    """Two changes of one kind, author and date, with something between them.

    What stands between keeps them apart, so each is accepted or rejected on its
    own.
    """

    first: Change
    between: Mark
    second: Change


@dataclasses.dataclass(frozen=True)
class Branches:
    """Content that Word versions read differently."""

    choice: tuple[Node, ...]
    fallback: tuple[Node, ...] | None


@dataclasses.dataclass(frozen=True)
class Simple:
    """A field written as one element."""

    instruction: str


type Node = Mark | Change | Replacement | Parted | Branches | Simple

_CODES = [
    *("PAGE", "DATE", " page ", "IF", "HYPERLINK", "PA", "GE"),
    *("INCLUDETEXT", "INCLUDE", "TEXT", "=", "", " "),
]
_PIECES = [
    *(" ", "\t", "\xa0", "\\", '"', "\\l", "\\o", "\\*", "\\@", "\\h"),
    *("http", "s", ":", "https://a", "mailto:", "tel:", "file", "//a"),
    *("#", "x", "*", "l", "PAGE", "a b", '\\"'),
]
_SWITCHES = [f"\\{letter}" for letter in "lothnm*@"]
_ADDRESSES = [
    *("https://a", '"https://a"', "http://a", "mailto:a", "tel:1", "#x"),
    *("file:x", "ftp:x", "//a", "\\\\a", "htt"),
]
_TAGS = st.sampled_from(["ins", "del", "moveTo", "moveFrom"])
_FORMS = st.integers(0, 3)


def _marks(kind: str, value: str = "") -> st.SearchStrategy[Mark]:
    return st.builds(Mark, st.just(kind), st.just(value), _FORMS)


def _letters(texts: st.SearchStrategy[str]) -> st.SearchStrategy[Mark]:
    return st.builds(Mark, st.just("char"), texts, _FORMS)


_JOINED = st.lists(st.sampled_from(_PIECES), min_size=2, max_size=6).map(
    "".join
)
_TEXTS = _letters(st.sampled_from(_CODES) | st.sampled_from(_PIECES) | _JOINED)
# Spaces that are not an ASCII one, as ordinary text.
_BLANKS = _marks("space") | st.builds(
    Mark,
    st.just("space"),
    st.sampled_from(["\xa0", "\u3000", " \u2003"]),
    _FORMS,
)
_OBJECTS = st.builds(Mark, st.just("object"), st.just(""), st.integers(0, 11))
_EQUATIONS = st.builds(
    Mark, st.just("equation"), st.just(""), st.integers(0, 7)
)
_OTHER = st.one_of(_BLANKS, _marks("text"), _marks("break"))
# A switch, an address or anything else, mostly parted from what is before it.
_ARGUMENT = st.builds(
    str.__add__,
    st.sampled_from([" ", " ", " ", "", "\t"]),
    st.one_of(*map(st.sampled_from, (_SWITCHES, _ADDRESSES, _PIECES))),
)
_LINKS = st.builds(
    lambda start, rest: f"{start}HYPERLINK{rest}",
    st.sampled_from(["", " "]),
    st.lists(_ARGUMENT, max_size=4).map("".join),
)
# What mostly leaves a field allowed, so that many documents are accepted.
_HARMLESS = st.one_of(
    _letters(st.sampled_from([" x ", ' "https://a" ', "\\h "])),
    _marks("space"),
)


def _has_break(node: Node) -> bool:
    if isinstance(node, Mark):
        return node.kind == "break"
    if isinstance(node, Change):
        return any(map(_has_break, node.content))
    if isinstance(node, Replacement | Parted):
        return _has_break(node.first) or _has_break(node.second)
    if isinstance(node, Branches):
        return any(map(_has_break, (*node.choice, *(node.fallback or ()))))
    return False


@st.composite
def _branches(draw: st.DrawFn, span: tuple[Node, ...]) -> Branches:
    other = draw(st.sampled_from([None, (), span, span[:1]]))
    if other is None or draw(st.booleans()):
        return Branches(span, other)
    return Branches(other, span)


@st.composite
def _replacement(draw: st.DrawFn, span: tuple[Node, ...]) -> Replacement:
    """Types a code over the items, or takes them for text typed over.

    Returns:
        The deletion and the insertion, in either order.
    """
    typed = (draw(_letters(st.sampled_from(_CODES))),)
    deleted, inserted = draw(st.sampled_from([(span, typed), (typed, span)]))
    changes = [Change("del", deleted), Change("ins", inserted)]
    if draw(st.booleans()):
        changes.reverse()
    return Replacement(*changes)


@st.composite
def _changed(
    draw: st.DrawFn, items: list[Node], typing_over: bool = True
) -> tuple[Node, ...]:
    """Puts some spans of the items in tracked changes or branches.

    With `typing_over`, some are typed over instead.

    Returns:
        The items.
    """
    items = list(items)
    for _ in range(draw(st.integers(0, 3))):
        if not items:
            break
        start = draw(st.integers(0, len(items) - 1))
        end = draw(st.integers(start + 1, min(len(items), start + 4)))
        span = tuple(items[start:end])
        # Branches stand inside one paragraph.
        if not any(map(_has_break, span)) and draw(st.integers(0, 4)) == 0:
            items[start:end] = [draw(_branches(span))]
            continue
        if typing_over and draw(st.integers(0, 3)) == 0:
            items[start:end] = [draw(_replacement(span))]
            continue
        cuts = draw(st.frozensets(st.integers(1, 3), max_size=2))
        items[start:end] = [
            Change(draw(_TAGS), span, cuts, draw(st.booleans()))
        ]
    return tuple(items)


@st.composite
def _field(draw: st.DrawFn, depth: int = 2) -> list[Node]:
    """A field that is often allowed, perhaps with a field inside it.

    Returns:
        Its items.
    """
    code = draw(_letters(st.sampled_from(_CODES) | _LINKS))
    items: list[Node] = [draw(_marks("begin")), code]
    extra = st.one_of(_TEXTS, _OTHER) if draw(st.booleans()) else _HARMLESS
    items += draw(st.lists(extra, max_size=3))
    if depth and draw(st.integers(0, 3)) == 0:
        place = draw(st.integers(1, len(items)))
        items[place:place] = draw(_field(depth - 1))
    if draw(st.booleans()):
        items.append(draw(_marks("separate")))
        items += draw(st.lists(_OTHER, max_size=2))
    items.append(draw(_marks("finish")))
    return items


@st.composite
def fields(draw: st.DrawFn) -> tuple[Node, ...]:
    """One or two fields with changes, some of them inside other changes.

    Returns:
        The document.
    """
    items: list[Node] = []
    for _ in range(draw(st.integers(1, 2))):
        if draw(st.integers(0, 6)) == 0:
            items.append(Simple(draw(st.sampled_from(_CODES))))
        else:
            items += draw(_field())
    nodes = draw(_changed(items))
    return nodes if draw(st.booleans()) else draw(_changed(list(nodes)))


@st.composite
def edited(draw: st.DrawFn) -> tuple[Node, ...]:
    """A field of a listed code with tracked edits, which is often allowed.

    Returns:
        The document.
    """
    code = draw(_letters(st.sampled_from(["PAGE", "DATE", " page ", "IF "])))
    switches = draw(st.lists(st.one_of(_HARMLESS, _TEXTS), max_size=1))
    harmless = draw(st.lists(_HARMLESS, max_size=2))
    items: list[Node] = [draw(_marks("begin")), code, *harmless, *switches]
    items.append(draw(_marks("finish")))
    # At least one change: of the whole field, or of something inside it.
    start, end = draw(
        st.sampled_from([(0, len(items)), (1, len(items) - 1), (2, 3)])
    )
    if items[start:end]:
        span = tuple(items[start:end])
        items[start:end] = [Change(draw(_TAGS), span)]
    return draw(_changed(items))


@st.composite
def disorder(draw: st.DrawFn) -> tuple[Node, ...]:
    """Anything between the start and the end of a field.

    Returns:
        The document.
    """
    anything = st.one_of(
        _TEXTS,
        _OTHER,
        _marks("begin"),
        _marks("separate"),
        _marks("finish"),
        st.builds(Simple, st.sampled_from(_CODES)),
    )
    items = draw(st.lists(anything, max_size=8))
    return draw(
        _changed([draw(_marks("begin")), *items, draw(_marks("finish"))])
    )


@st.composite
def links(draw: st.DrawFn) -> tuple[Node, ...]:
    """One link whose address and switches are in pieces, some of them changed.

    Some pieces are blanks written as ordinary text.

    Returns:
        The document.
    """
    pieces = draw(st.lists(_letters(_ARGUMENT) | _BLANKS, max_size=5))
    start = draw(_letters(st.just("HYPERLINK")))
    return draw(
        _changed(
            [
                draw(_marks("begin")),
                start,
                *pieces,
                draw(_marks("finish")),
            ],
            # A typed code mostly refuses a link, so none is typed here.
            typing_over=False,
        )
    )


@st.composite
def parted(draw: st.DrawFn) -> tuple[Node, ...]:
    """Fields with results, inserted or deleted around what parts them.

    An object or an equation stands anywhere, so it can part a field's marks
    from each other.

    Returns:
        The document.
    """
    items: list[Node] = []
    for _ in range(draw(st.integers(1, 2))):
        code = draw(_letters(st.sampled_from(["PAGE", "DATE", "IF "])))
        items += [draw(_marks("begin")), code, draw(_marks("separate"))]
        items.append(draw(_marks("finish")))
    place = draw(st.integers(1, len(items) - 1))
    tag = draw(_TAGS)
    first = Change(tag, tuple(items[:place]))
    second = Change(tag, tuple(items[place:]))
    return (Parted(first, draw(_OBJECTS | _EQUATIONS), second),)
