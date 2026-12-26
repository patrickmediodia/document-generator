"""Judges the whole workbook that holds a chart's data."""

from collections.abc import Iterable
import io
import posixpath
import zipfile

from lxml import etree

from app import errors
from app.word import refusals
from app.word.package import archive
from app.word.package import parts
from app.word.package import xml_reading
from app.word.rules import addresses
from app.word.rules import part_types

MAX_WORKBOOK_BYTES = 10 * 1024 * 1024


_CHART_TYPES = (
    "application/vnd.openxmlformats-officedocument.drawingml.chart+xml",
    "application/vnd.ms-office.chartex+xml",
)


def checked_embedding(node: etree._Element, source_type: str | None) -> bool:
    """Checks that only a chart embeds a package, and tells whether this does.

    Args:
        node: One Relationship element of the document.
        source_type: The content type of the part it belongs to.

    Returns:
        True if it embeds a package.

    Raises:
        errors.RefusedError: A part other than a chart embeds a package.
    """
    if not node.get("Type", "").lower().endswith("/package"):
        return False
    if source_type not in _CHART_TYPES:
        raise errors.RefusedError(*refusals.NOT_A_CHART_WORKBOOK)
    return True


def _check_names(names: Iterable[str]) -> None:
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


def _check_relationship(node: etree._Element) -> None:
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


def _verify(workbook: archive.Archive) -> None:
    """Reads every entry of a workbook, including those nothing else reads.

    Raises:
        errors.RefusedError: An entry has not the size or checksum it declares.
    """
    try:
        workbook.verify()
    except zipfile.BadZipFile as error:
        raise errors.RefusedError(*refusals.DAMAGED) from error


def _check_contents(workbook: archive.Archive) -> None:
    """Checks what an opened workbook holds and refers to.

    Raises:
        errors.RefusedError: It is too large or damaged, or holds macros,
            outside links, data connections or embedded objects.
    """
    if sum(map(workbook.size, workbook.names)) > MAX_WORKBOOK_BYTES:
        raise errors.RefusedError(*refusals.TOO_LARGE)
    # The limit above counts declared sizes, so they must be true.
    _verify(workbook)
    _check_names(workbook.names)
    if "[content_types].xml" in workbook.names:
        part_types.check(parts.content_types(workbook))
    for name in workbook.names:
        if name.endswith(".rels"):
            root = xml_reading.parse(workbook.read(name))
            for node in parts.relationship_elements(root):
                _check_relationship(node)


def check(package: archive.Archive, name: str) -> None:
    """Accepts only an ordinary workbook as an embedded package.

    Args:
        package: The document.
        name: The lower-case name that the embedded package should have.

    Raises:
        errors.RefusedError: The embedded package is anything else.
    """
    if name.endswith((".xlsm", ".xlsb", ".xltm")):
        raise errors.RefusedError(*refusals.MACROS)
    if not name.endswith(".xlsx") or name not in package.names:
        raise errors.RefusedError(*refusals.NOT_A_CHART_WORKBOOK)
    try:
        with zipfile.ZipFile(io.BytesIO(package.read(name))) as zipped:
            _check_contents(archive.Archive(zipped))
    except (zipfile.BadZipFile, ValueError) as error:
        raise errors.RefusedError(*refusals.NOT_A_CHART_WORKBOOK) from error
