"""Names the XML namespaces and steps that several modules read."""

from lxml import etree

WORD = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
WORD_2010 = "{http://schemas.microsoft.com/office/word/2010/wordml}"
WORD_2012 = "{http://schemas.microsoft.com/office/word/2012/wordml}"
COMPATIBILITY = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
MATH = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
OFFICE_VML = "{urn:schemas-microsoft-com:office:office}"
# Without braces, because relationship types start with it too.
OFFICE_RELATIONSHIPS = (
    "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
)


def parent_of(node: etree._Element) -> etree._Element:
    """Reads the parent of an element that has one.

    Returns:
        The parent.

    Raises:
        LookupError: It has none.
    """
    parent = node.getparent()
    if parent is None:
        raise LookupError(node.tag)
    return parent


def child_of(node: etree._Element, tag: str) -> etree._Element:
    """Reads the child that an element is known to have.

    Returns:
        The first child with the tag.

    Raises:
        LookupError: It has none with this tag.
    """
    child = node.find(tag)
    if child is None:
        raise LookupError(tag)
    return child
