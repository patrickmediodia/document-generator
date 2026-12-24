"""Judges the workbook that holds a chart's data."""

from collections.abc import Iterable
import posixpath

from lxml import etree

from app.word.rules import addresses
from app.word.rules import refusals


def check_names(names: Iterable[str]) -> None:
    """Refuses a workbook by the names of what it holds.

    Args:
        names: The lower-case names of the workbook's entries.

    Raises:
        errors.RefusedError: It holds macros, links, connections or objects.
    """
    for name in names:
        if name.endswith("vbaproject.bin"):
            raise refusals.macros()
        if name == "xl/connections.xml" or posixpath.dirname(name) in (
            "xl/externallinks",
            "xl/embeddings",
            "xl/activex",
            "xl/querytables",
        ):
            raise refusals.workbook()


def check_relationship(node: etree._Element) -> None:
    """Refuses a workbook's relationship that reaches outside.

    Args:
        node: One Relationship element.

    Raises:
        errors.RefusedError: The relationship is not allowed.
    """
    kind = node.get("Type", "").lower()
    target = node.get("Target", "")
    if kind.endswith(
        (
            "/externallink",
            "/externallinkpath",
            "/connections",
            "/querytable",
            "/package",
            "/oleobject",
            "/control",
            "/activexcontrolbinary",
        )
    ):
        raise refusals.workbook()
    if node.get("TargetMode", "").lower() == "external":
        if not (
            kind.endswith("/hyperlink") and addresses.is_allowed_link(target)
        ):
            raise refusals.workbook()
    elif addresses.is_address(target):
        raise refusals.workbook()
