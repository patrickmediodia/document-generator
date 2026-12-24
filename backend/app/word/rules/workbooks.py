"""Judges the workbook that holds a chart's data."""

from collections.abc import Iterable
import posixpath

from lxml import etree

from app import errors
from app.word import parts
from app.word import refusals
from app.word.rules import addresses
from app.word.rules import part_types

MAX_WORKBOOK_BYTES = 10 * 1024 * 1024


def check_names(names: Iterable[str]) -> None:
    """Refuses a workbook by the names of what it holds.

    Args:
        names: The lower-case names of the workbook's entries.

    Raises:
        errors.RefusedError: It holds macros, links, connections or objects.
    """
    for name in names:
        if name.endswith("vbaproject.bin"):
            raise errors.RefusedError(*refusals.MACROS)
        if name == "xl/connections.xml" or posixpath.dirname(name) in (
            "xl/externallinks",
            "xl/embeddings",
            "xl/activex",
            "xl/querytables",
        ):
            raise errors.RefusedError(*refusals.WORKBOOK)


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
        raise errors.RefusedError(*refusals.WORKBOOK)
    if node.get("TargetMode", "").lower() == "external":
        if not (
            kind.endswith("/hyperlink") and addresses.is_allowed_link(target)
        ):
            raise errors.RefusedError(*refusals.WORKBOOK)
    elif addresses.is_address(target):
        raise errors.RefusedError(*refusals.WORKBOOK)


class Workbook(parts.Parts, part_types.PartTypes):
    """The package that holds a chart's data."""

    def check_as_workbook(self) -> None:
        """Checks the package as a chart's workbook.

        Raises:
            errors.RefusedError: It is too large, or holds macros, outside
                links, data connections or embedded objects.
        """
        size = sum(entry.file_size for entry in self._archive.infolist())
        if size > MAX_WORKBOOK_BYTES:
            raise errors.RefusedError(*refusals.TOO_LARGE)
        check_names(self._entries)
        if "[content_types].xml" in self._entries:
            self._check_types(self._content_types())
        for name in self._entries:
            if name.endswith(".rels"):
                for node in self._xml(name).iter(f"{parts._RELS}Relationship"):
                    check_relationship(node)
