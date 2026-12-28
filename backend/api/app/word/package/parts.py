"""Finds a package's parts: their types and what they link to."""

from collections.abc import Iterable, Iterator, Mapping
import posixpath
import urllib.parse

from lxml import etree

from app import errors
from app.word import markup
from app.word import media_types
from app.word import refusals
from app.word.package import archive
from app.word.package import xml_reading

_RELS = "{http://schemas.openxmlformats.org/package/2006/relationships}"
_OFFICE = f"{markup.OFFICE_RELATIONSHIPS}/"
_TYPES = "{http://schemas.openxmlformats.org/package/2006/content-types}"
# The relationship types that hold fields, in the order they are read.
_FIELD_PARTS = tuple(
    _OFFICE + name for name in ("header", "footer", "footnotes", "endnotes")
)


def _names(source: str, paths: Iterable[str]) -> Iterator[str]:
    """Resolves paths from a part's folder, each distinct one once.

    Yields:
        The lower-case name each distinct path points to.
    """
    folder = posixpath.join("/", posixpath.dirname(source))
    seen: set[str] = set()
    for spelled in paths:
        path = posixpath.normpath(spelled).lower()
        if path not in seen:
            seen.add(path)
            joined = posixpath.join(folder, path)
            yield posixpath.normpath(joined).lstrip("/").lower()


def linked_names(source: str, targets: Iterable[str]) -> Iterator[str]:
    """Finds the parts that relationships of one part point to.

    Targets that differ only in spelling are resolved once, because the
    source's name can be long and a target can be repeated many times.

    Yields:
        The lower-case name each distinct target points to.
    """
    return _names(source, map(urllib.parse.unquote, targets))


def _readings(target: str) -> Iterable[str]:
    """Spells a target as the app and as LibreOffice read it.

    Returns:
        The target decoded and as written up to any "#" or "?", once if both
        are the same.
    """
    written = target.partition("#")[0].partition("?")[0]
    return dict.fromkeys((urllib.parse.unquote(target), written))


def readable_names(source: str, targets: Iterable[str]) -> Iterator[str]:
    """Finds every part that the app or LibreOffice could read for targets.

    Yields:
        The lower-case name of each.
    """
    return _names(
        source, (path for target in targets for path in _readings(target))
    )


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


def leads_to_relationships(targets: Iterable[str]) -> bool:
    """Tells whether any target is a relationships part, by its own spelling.

    Returns:
        True if one is.
    """
    # The end of a path is the same before it is joined to its source.
    return any(
        posixpath.normpath(path).lower().endswith(".rels")
        for target in set(targets)
        for path in _readings(target)
    )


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

    Returns:
        Each Relationship element.
    """
    return root.iter(f"{_RELS}Relationship")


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
