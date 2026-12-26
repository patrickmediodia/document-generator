"""Judges the drawings of a part: VML shapes here, SVG pictures aside."""

from collections.abc import Iterator

from lxml import etree

from app.word import markup
from app.word.rules import svg_pictures


def _check_vml(nodes: Iterator[etree._Element]) -> None:
    relationship = f"{{{markup.OFFICE_RELATIONSHIPS}}}"
    for node in nodes:
        for key, value in node.items():
            # A relationship ID is judged with its relationship.
            if key.startswith(relationship):
                continue
            outside = value and not value.startswith("#")
            svg_pictures.refuse_if(
                outside
                and svg_pictures.local_name(key)
                in svg_pictures.ADDRESS_ATTRIBUTES
            )


def check(name: str, root: etree._Element) -> None:
    """Refuses a part with a drawing that points outside the document.

    Args:
        name: The part's lower-case name.
        root: The part's root element.

    Raises:
        errors.RefusedError: A shape or picture refers to something outside.
    """
    if root.tag == svg_pictures.ROOT or name.endswith(".svg"):
        svg_pictures.check(root)
    elif name.endswith(".vml"):
        _check_vml(root.iter(etree.Element))
    else:
        _check_vml(
            root.iter(
                "{urn:schemas-microsoft-com:vml}*",
                f"{markup.OFFICE_VML}*",
                "{urn:schemas-microsoft-com:office:word}*",
            )
        )
