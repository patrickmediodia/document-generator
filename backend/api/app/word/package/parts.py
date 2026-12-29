"""Finds a package's parts: their types and what they link to."""

from collections.abc import Iterable, Iterator, Mapping
import posixpath
import re
import urllib.parse

from lxml import etree

from app import errors
from app.word import markup
from app.word import media_types
from app.word import refusals
from app.word.package import archive
from app.word.package import xml_reading

_OFFICE = f"{markup.OFFICE_RELATIONSHIPS}/"
_TYPES = "{http://schemas.openxmlformats.org/package/2006/content-types}"
# The relationship types that hold fields, in the order they are read.
_FIELD_PARTS = tuple(
    _OFFICE + name for name in ("header", "footer", "footnotes", "endnotes")
)
# The "." or ".." steps that a normalized path can start with.
_LEADING_STEPS = re.compile(r"\.\Z|(?:\.\.(?:/|\Z))*")


class _Folder:
    """The folder of a part, to which normalized paths are joined."""

    def __init__(self, source: str) -> None:
        # Normalizing a long name again for each target takes too long, so
        # it is only cut where a step ends.
        self._name = posixpath.join(posixpath.dirname(source), "")
        self._ends = [0, *(m.end() for m in re.finditer("/", self._name))]

    def join(self, path: str) -> str:
        """Names what a normalized path leads to from this folder.

        Returns:
            The name from the top of the package.
        """
        if path.startswith("/"):
            return path.lstrip("/")
        rest = _LEADING_STEPS.sub("", path, count=1)
        up = path.removesuffix(rest).count("..")
        parent = self._name[: self._ends[max(0, len(self._ends) - 1 - up)]]
        return (parent + rest).rstrip("/")


def linked_names(
    source: str, targets: Iterable[str], *, decoded: bool = True
) -> Iterator[str]:
    """Finds the parts that relationships of one part point to.

    Targets that differ only in spelling are resolved once, because the
    source's name can be long and a target can be repeated many times.

    Args:
        source: The part's lower-case name.
        targets: The targets as the relationships write them.
        decoded: Whether "%" escapes stand for other characters. LibreOffice
            opens a picture by the name as it is written.

    Yields:
        The lower-case name each distinct target points to.
    """
    folder = _Folder(source)
    seen: set[str] = set()
    for target in targets:
        written = urllib.parse.unquote(target) if decoded else target
        path = posixpath.normpath(written).lower()
        if path not in seen:
            seen.add(path)
            yield folder.join(path)


def rels_name(source: str) -> str:
    """Names the relationships part of a part.

    Returns:
        The name it has in the _rels folder beside the part.
    """
    folder, base = posixpath.split(source)
    return posixpath.join(folder, "_rels", f"{base}.rels")


def source_of(name: str) -> str:
    """Names the part that a relationships part belongs to.

    Returns:
        The source's name, or an empty string for the package itself.
    """
    folder, base = posixpath.split(name)
    return posixpath.join(posixpath.dirname(folder), base.removesuffix(".rels"))


def is_xml(name: str, content_type: str) -> bool:
    """Tells whether a part is read as XML, by its name or its type.

    Returns:
        True if it is.
    """
    return name.endswith(
        (".xml", ".rels", ".vml", ".svg")
    ) or content_type.endswith(("xml", "vmldrawing"))


def relationship_elements(root: etree._Element) -> Iterator[etree._Element]:
    """Finds the relationships that a relationships part lists.

    LibreOffice reads an entry whatever its namespace, so all of them count.

    Returns:
        Each Relationship element.
    """
    return root.iter("{*}Relationship")


def content_types(package: archive.Archive) -> dict[str, str]:
    """Reads the content type list.

    Returns:
        The lower-case declared type of each part.

    Raises:
        errors.RefusedError: The list is missing or cannot be accepted.
    """
    name = "[content_types].xml"
    if name not in package.names:
        raise errors.RefusedError(*refusals.NOT_WORD)
    if package.size(name) > xml_reading.MAX_XML_BYTES:
        raise errors.RefusedError(*refusals.TOO_LARGE)
    root = xml_reading.parse(package.read(name))
    defaults = {
        node.get("Extension", "").lower(): node.get("ContentType", "").lower()
        for node in root.iter(f"{_TYPES}Default")
    }
    overrides = {
        node.get("PartName", "").lstrip("/").lower(): node.get(
            "ContentType", ""
        ).lower()
        for node in root.iter(f"{_TYPES}Override")
    }
    # Many entries can share one long type, so none of them copies it.
    return {
        part: overrides.get(part, defaults.get(part.rpartition(".")[2], ""))
        for part in package.names
    }


def _targets(package: archive.Archive, source: str) -> list[tuple[str, str]]:
    """Reads the relationships of a part.

    Returns:
        The type and target of each relationship.

    Raises:
        errors.RefusedError: The relationships cannot be accepted.
    """
    name = rels_name(source)
    if name not in package.names:
        return []
    if package.size(name) > xml_reading.MAX_XML_BYTES:
        raise errors.RefusedError(*refusals.TOO_LARGE)
    root = xml_reading.parse(package.read(name))
    return [
        (node.get("Type", ""), node.get("Target", ""))
        for node in relationship_elements(root)
    ]


def main_part(package: archive.Archive, types: Mapping[str, str]) -> str:
    """Finds the part that holds a Word document's body.

    Args:
        package: The package.
        types: The content type of each part.

    Returns:
        The part's name.

    Raises:
        errors.RefusedError: The package is not a Word document, or the part is
            missing.
    """
    documents = (
        target
        for kind, target in _targets(package, "")
        if kind == f"{_OFFICE}officeDocument"
    )
    main = next(linked_names("", documents), None)
    if main is None:
        raise errors.RefusedError(*refusals.NOT_WORD)
    if main not in package.names:
        raise errors.RefusedError(*refusals.DAMAGED)
    if types[main] not in media_types.MAIN_PARTS:
        raise errors.RefusedError(*refusals.NOT_WORD)
    return main


def field_part_names(package: archive.Archive, main: str) -> list[str]:
    """Lists the parts that can hold fields.

    Args:
        package: The package.
        main: The main part's name.

    Returns:
        The main part, then each part it links to, once, in reading order.

    Raises:
        errors.RefusedError: A linked part is missing.
    """
    declared = _targets(package, main)
    linked: dict[str, int] = {}
    for order, wanted in enumerate(_FIELD_PARTS):
        targets = (target for kind, target in declared if kind == wanted)
        for name in linked_names(main, targets):
            if name not in package.names:
                raise errors.RefusedError(*refusals.DAMAGED)
            linked.setdefault(name, order)
    linked.pop(main, None)
    ordered = sorted(linked, key=lambda n: (linked[n], len(n), n))
    return [main, *ordered]


def styles_part(package: archive.Archive, main: str) -> str | None:
    """Finds the part that holds the styles.

    Args:
        package: The package.
        main: The main part's name.

    Returns:
        The part's name, or None if there is none.

    Raises:
        errors.RefusedError: The relationships cannot be accepted.
    """
    targets = (
        target
        for kind, target in _targets(package, main)
        if kind == f"{_OFFICE}styles"
    )
    name = next(linked_names(main, targets), None)
    return name if name in package.names else None
