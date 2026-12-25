"""Damages a sample document in the way that a number chooses.

The XML stays readable, so that the damage reaches the rules for its content.
"""

from collections.abc import Callable
import copy
import io
import random
import zipfile

import damage_samples
import documents
from lxml import etree

_WORD = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_PROPERTIES = f"{_WORD}sdtPr"
_NAMES = ("who", "a", "day", "list", "tick", "rich", "")
_TEXTS = ("{{who}}", "{{tick}}", "{{a}}", "{{", "}}", " ", "", "x\n")
_VALUES = ("", "0", "1", "none", "contentLocked", "begin", "end", "who")
# What can stand in a box's properties.
_BOX_PROPERTIES = (
    "",
    documents.TEXT,
    documents.DATE,
    documents.CHECKBOX,
    documents.choices("dropDownList", ("Choose", "none"), ("One", "1")),
    documents.choices("comboBox", ("Two", "2")),
    "<w:showingPlcHdr/>",
    '<w:lock w:val="contentLocked"/>',
    "<w:group/>",
    "<w:picture/>",
)
# Elements that hold others, innermost last.
_WRAPPERS = (
    ("w:p",),
    ("w:r",),
    ("w:hyperlink",),
    ("w:ins",),
    ("w:del",),
    ("w:fldSimple",),
    ("w:sdt", "w:sdtContent"),
    ("w:customXml",),
    ("w:tbl", "w:tr", "w:tc"),
    ("w:txbxContent",),
    ("mc:AlternateContent", "mc:Fallback"),
)


def _snippet(xml: str) -> list[etree._Element]:
    return list(etree.fromstring(documents.part("root", xml)))


def _some(chooser: random.Random, root: etree._Element) -> etree._Element:
    """Picks an element below a root.

    Returns:
        The element, or the root of a part that has none left.
    """
    return chooser.choice(list(root.iter(etree.Element))[1:] or [root])


def _remove(chooser: random.Random, root: etree._Element) -> None:
    node = _some(chooser, root)
    parent = node.getparent()
    if parent is not None:
        parent.remove(node)


def _copy(chooser: random.Random, root: etree._Element) -> None:
    copied = copy.deepcopy(_some(chooser, root))
    _some(chooser, root).append(copied)


def _move(chooser: random.Random, root: etree._Element) -> None:
    node, target = _some(chooser, root), _some(chooser, root)
    # An element cannot go into itself.
    if target is not node and node not in target.iterancestors():
        target.insert(chooser.randrange(len(target) + 1), node)


def _unwrap(chooser: random.Random, root: etree._Element) -> None:
    node = _some(chooser, root)
    parent = node.getparent()
    if parent is not None:
        for child in list(node):
            node.addprevious(child)
        parent.remove(node)


def _wrap(chooser: random.Random, root: etree._Element) -> None:
    node = _some(chooser, root)
    if node is root:
        return
    opening = closing = ""
    names = chooser.choice(_WRAPPERS)
    for name in names:
        opening, closing = f"{opening}<{name}>", f"</{name}>{closing}"
    (outer,) = _snippet(opening + closing)
    node.addprevious(outer)
    inner = next(
        reversed(list(outer.iter(etree.Element))),
    )
    inner.append(node)


def _change_box(chooser: random.Random, root: etree._Element) -> None:
    """Changes what kind of box one is, or how it behaves."""
    boxes = list(root.iter(_PROPERTIES))
    if not boxes:
        return
    properties = chooser.choice(boxes)
    if chooser.random() < 0.5:
        for child in list(properties):
            if child.tag not in (f"{_WORD}tag", f"{_WORD}alias"):
                properties.remove(child)
    properties.extend(_snippet(chooser.choice(_BOX_PROPERTIES)))


def _rename_box(chooser: random.Random, root: etree._Element) -> None:
    tags = list(root.iter(f"{_WORD}tag"))
    if tags:
        chooser.choice(tags).set(f"{_WORD}val", chooser.choice(_NAMES))


def _change_text(chooser: random.Random, root: etree._Element) -> None:
    texts = list(root.iter(f"{_WORD}t", f"{_WORD}instrText"))
    if texts:
        node = chooser.choice(texts)
        old = node.text or ""
        cut = chooser.randrange(len(old) + 1)
        node.text = old[:cut] + chooser.choice(_TEXTS) + old[cut:]


def _change_attribute(chooser: random.Random, root: etree._Element) -> None:
    node = _some(chooser, root)
    if node.attrib:
        name = chooser.choice(sorted(str(key) for key in node.attrib))
        node.set(name, chooser.choice(_VALUES))


_KINDS: tuple[Callable[[random.Random, etree._Element], None], ...] = (
    _remove,
    _copy,
    _move,
    _unwrap,
    _wrap,
    _change_box,
    _rename_box,
    _change_text,
    _change_attribute,
)


def _is_content(name: str) -> bool:
    return name.startswith("word/") and not name.endswith(".rels")


def build(number: int) -> bytes:
    """Damages one of the samples.

    Args:
        number: What decides the sample and the damage.

    Returns:
        The file, the same for the same number.
    """
    chooser = random.Random(number)
    sample = chooser.choice(damage_samples.SAMPLES)
    with zipfile.ZipFile(io.BytesIO(sample)) as zipped:
        entries = {name: zipped.read(name) for name in zipped.namelist()}
    roots = {
        name: etree.fromstring(content)
        for name, content in entries.items()
        if _is_content(name)
    }
    for _ in range(chooser.randint(1, 4)):
        chooser.choice(_KINDS)(chooser, roots[chooser.choice(sorted(roots))])
    for name, root in roots.items():
        entries[name] = etree.tostring(root)
    return documents.archive(entries)
