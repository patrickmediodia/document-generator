"""Reads one content control: its kind and what can fill it."""

from lxml import etree

from app.word import markup
from app.word import names
from app.word import places

_W14 = "{http://schemas.microsoft.com/office/word/2010/wordml}"
_W15 = "{http://schemas.microsoft.com/office/word/2012/wordml}"
_SDT = f"{markup.WORD}sdt"
# Controls that only wrap other content.
_CONTAINERS = (
    f"{markup.WORD}docPartObj",
    f"{markup.WORD}docPartList",
    f"{markup.WORD}citation",
    f"{markup.WORD}bibliography",
    f"{markup.WORD}equation",
    f"{_W15}repeatingSectionItem",
)
_UNSUPPORTED = (f"{markup.WORD}picture", f"{_W15}repeatingSection")
_LOCKS = ("contentLocked", "sdtContentLocked")
# Content that a plain text value cannot replace.
_OBJECTS = (
    f"{markup.WORD}tbl",
    f"{markup.WORD}drawing",
    f"{markup.WORD}pict",
    f"{markup.WORD}object",
)
_REMOVED = (f"{markup.WORD}del", f"{markup.WORD}moveFrom")
_CONTROL_TYPES = {
    f"{markup.WORD}text": places.Kind.TEXT,
    f"{markup.WORD}date": places.Kind.DATE,
    f"{markup.WORD}dropDownList": places.Kind.CHOICE,
    f"{markup.WORD}comboBox": places.Kind.CHOICE,
    f"{_W14}checkbox": places.Kind.CHECKBOX,
}


def _value(node: etree._Element, name: str = "val") -> str:
    return node.get(f"{markup.WORD}{name}", "")


def _text(node: etree._Element) -> str:
    return "".join(run.text or "" for run in node.iter(f"{markup.WORD}t"))


def _options(
    choice: etree._Element, prompt: str | None
) -> tuple[tuple[str, str], ...]:
    """Reads the items of a list, leaving out empty ones and the prompt.

    Returns:
        The label and value of each item.
    """
    options: list[tuple[str, str]] = []
    for item in choice.iter(f"{markup.WORD}listItem"):
        value = _value(item, "value")
        label = _value(item, "displayText") or value
        if value and label != prompt:
            options.append((label, value))
    return tuple(options)


def _deleted(content: etree._Element) -> bool:
    """Checks whether tracked changes removed every run of some content.

    Content with controls of its own is judged control by control.

    Returns:
        True if nothing is left.
    """
    if next(content.iter(_SDT), None) is not None:
        return False
    removed = False
    walker = etree.iterwalk(
        content, events=("start",), tag=(*_REMOVED, f"{markup.WORD}r")
    )
    for _, node in walker:
        if node.tag not in _REMOVED:
            return False
        # Skipping what it holds counts each removed run once.
        walker.skip_subtree()
        removed = (
            removed or next(node.iter(f"{markup.WORD}r"), None) is not None
        )
    return removed


def _names(values: dict[str, str]) -> tuple[str, str]:
    """Reads a control's tag and title.

    Returns:
        The name the control matches by, and its title.
    """
    title = names._valid_name(values.get(f"{markup.WORD}alias", ""))
    tag = names._valid_name(values.get(f"{markup.WORD}tag", ""))
    # A tag of only underscores has nothing to match by.
    return tag if names._key(tag) else title, title


def _holds_fields(content: etree._Element) -> bool:
    """Checks whether content has controls or markers of its own.

    Returns:
        True if it does.
    """
    text: list[str] = []
    for node in content.iter(f"{markup.WORD}sdt", f"{markup.WORD}t"):
        if node.tag == f"{markup.WORD}sdt":
            return True
        text.append(node.text or "")
    joined = "".join(text)
    return "{{" in joined or "}}" in joined


def _plain(content: etree._Element) -> bool:
    """Checks whether content is at most one paragraph of text.

    Returns:
        True if it is.
    """
    paragraphs = content.iter(f"{markup.WORD}p")
    next(paragraphs, None)
    return (
        next(paragraphs, None) is None
        and next(content.iter(*_OBJECTS), None) is None
    )


def _control_place(
    node: etree._Element,
    properties: etree._Element,
    content: etree._Element,
) -> places.Place:
    """Describes the place a control fills.

    Returns:
        The place, with an empty key if the control has no name.
    """
    kind_node = next(
        (child for child in properties if child.tag in _CONTROL_TYPES), None
    )
    kind = places.Kind.TEXT
    if kind_node is not None:
        kind = _CONTROL_TYPES[str(kind_node.tag)]
    values = {str(child.tag): _value(child) for child in properties}
    name, title = _names(values)
    date_format = None
    options: tuple[tuple[str, str], ...] = ()
    if kind_node is not None and kind is places.Kind.DATE:
        format_node = kind_node.find(f"{markup.WORD}dateFormat")
        if format_node is not None:
            date_format = _value(format_node) or None
    elif kind_node is not None and kind is places.Kind.CHOICE:
        showing = properties.find(f"{markup.WORD}showingPlcHdr") is not None
        options = _options(kind_node, _text(content) if showing else None)
    return places.Place(
        key=f"name:{names._key(name)}" if names._key(name) else "",
        kind=kind,
        label=title or names._label(name),
        element=node,
        titled=bool(title),
        date_format=date_format,
        options=options,
        allows_other=(
            kind_node is not None and kind_node.tag == f"{markup.WORD}comboBox"
        ),
    )
