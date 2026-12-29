"""Opens a Word file and returns the parts that can hold fields."""

from collections.abc import Collection, Iterable, Iterator, Mapping
import errno
import io
import struct
from typing import NamedTuple
import zipfile
import zlib

from lxml import etree

from app import errors
from app.word import markup
from app.word import refusals
from app.word.fields import left_reading
from app.word.package import archive
from app.word.package import parts
from app.word.package import xml_reading
from app.word.rules import part_types
from app.word.rules import pictures
from app.word.rules import relationship_uses
from app.word.rules import relationships
from app.word.rules import svg_pictures
from app.word.rules import workbooks
from app.word.rules import xml_parts


def _checked_workbook_targets(
    root: etree._Element, source: str, source_type: str | None
) -> Iterator[str]:
    """Checks each relationship of a part.

    Args:
        root: The relationships part.
        source: The name of the part they belong to.
        source_type: That part's content type.

    Yields:
        The target of each embedded package.

    Raises:
        errors.RefusedError: A relationship is not allowed.
    """
    # Worked out once, because the source's name can be long.
    depth = relationships.folder_depth(source)
    for node in parts.relationship_elements(root):
        relationships.check(node, depth)
        if workbooks.checked_embedding(node, source_type):
            yield node.get("Target", "")


def _check_workbooks(
    package: archive.Archive, names: Iterable[str], checked: set[str]
) -> None:
    """Checks each workbook once, however many charts link to it.

    Args:
        package: The document.
        names: The embedded packages that one part links to.
        checked: The workbooks already checked, which this adds to.
    """
    for name in names:
        if name not in checked:
            workbooks.check(package, name)
            checked.add(name)


def _check_xml_size(
    package: archive.Archive,
    types: Mapping[str, str],
    read: Collection[str],
) -> None:
    """Limits the XML of the whole document.

    Raises:
        errors.RefusedError: The XML parts are too large together.
    """
    total = sum(
        package.size(name)
        for name in package.names
        if name in read or parts.is_xml(name, types[name])
    )
    if total > xml_reading.MAX_XML_BYTES:
        raise errors.RefusedError(*refusals.TOO_LARGE)


def _types_by_id(
    root: etree._Element, shared: dict[frozenset[str], frozenset[str]]
) -> dict[str, frozenset[str]]:
    """Reads which types the relationships of one part have.

    Args:
        root: The relationships part, whose relationships are all allowed.
        shared: One copy of each set of types, which this adds to.

    Returns:
        The types of each relationship ID, which more than one can have.
    """
    found: dict[str, frozenset[str]] = {}
    for node in parts.relationship_elements(root):
        key = node.get("Id", "")
        kinds = found.get(key, frozenset()) | {node.get("Type", "")}
        found[key] = shared.setdefault(kinds, kinds)
    return found


def _xml_targets(root: etree._Element) -> Iterator[str]:
    """Finds what the relationships of one part say is XML.

    Yields:
        The target of each such relationship.
    """
    for node in parts.relationship_elements(root):
        if relationships.leads_to_xml(node):
            yield node.get("Target", "")


def _picture_names(source: str, root: etree._Element) -> Iterator[str]:
    """Finds the parts that the relationships of one part say are pictures.

    Yields:
        The lower-case name of each, in both readings of a "%" escape.
    """
    targets = [
        node.get("Target", "")
        for node in parts.relationship_elements(root)
        if relationships.leads_to_picture(node)
    ]
    yield from parts.linked_names(source, targets)
    escaped = (target for target in targets if "%" in target)
    yield from parts.linked_names(source, escaped, decoded=False)


def _drawings(package: archive.Archive, names: Iterable[str]) -> Iterator[str]:
    """Judges how each picture starts.

    Args:
        package: The document.
        names: The pictures that it holds.

    Yields:
        The name of each picture that is XML, so must be a drawing.

    Raises:
        errors.RefusedError: A picture is not in an allowed format.
    """
    for name in names:
        if pictures.is_drawing(package.start(name, pictures.START_BYTES)):
            yield name


class _Labels(NamedTuple):
    """What the relationships say that the other parts are."""

    # The types of each part's relationships, by the part and their IDs.
    used: dict[str, dict[str, frozenset[str]]]
    # The parts that a relationship's type says are XML.
    xml: set[str]
    # The parts that link to each of those, by the linked part.
    linkers: dict[str, list[str]]
    # The pictures that are XML, so must be drawings.
    drawings: set[str]


def _check_relationship_parts(
    package: archive.Archive,
    types: Mapping[str, str],
    left: left_reading.Reading,
) -> _Labels:
    """Parses and checks every relationships part.

    Args:
        package: The document.
        types: The content type of each part.
        left: Takes in the names that stay as they are, part by part.

    Returns:
        What the relationships say of the other parts.

    Raises:
        errors.RefusedError: A relationship or a workbook is not allowed.
    """
    found = _Labels({}, set(), {}, set())
    shared: dict[frozenset[str], frozenset[str]] = {}
    checked: set[str] = set()
    shown: set[str] = set()
    for name in package.names:
        if not name.endswith(".rels"):
            continue
        root = xml_reading.parse(package.read(name))
        source = parts.source_of(name)
        targets = _checked_workbook_targets(root, source, types.get(source))
        linked = parts.linked_names(source, targets)
        _check_workbooks(package, linked, checked)
        xml = list(parts.linked_names(source, _xml_targets(root)))
        found.xml.update(xml)
        # Only the list in the _rels folder beside a part is that part's.
        if name == parts.rels_name(source):
            found.used[source] = _types_by_id(root, shared)
            for part in xml:
                found.linkers.setdefault(part, []).append(source)
        # A name can be long, so those of no part are not kept.
        shown.update(
            name
            for name in _picture_names(source, root)
            if name in package.names
        )
        left.read(name, root, has_fields=False)
    found.drawings.update(_drawings(package, shown))
    return found


def _check_parts(
    package: archive.Archive,
    types: Mapping[str, str],
    field_parts: Collection[str],
    left: left_reading.Reading,
) -> list[etree._Element]:
    """Parses and checks every part that is read or labelled as XML.

    Args:
        package: The document.
        types: The content type of each part.
        field_parts: The parts that hold fields, in the order they are read.
        left: Takes in the names that stay as they are, part by part.

    Returns:
        The roots of the parts that hold fields, which are the only ones kept
        in memory.

    Raises:
        errors.RefusedError: A part holds content that is not allowed.
    """
    wanted = set(field_parts)
    _check_xml_size(package, types, wanted)
    kept: dict[str, etree._Element] = {}
    # A part is judged by its relationships, so they are all read first.
    labels = _check_relationship_parts(package, types, left)
    read = wanted | labels.xml | labels.drawings
    _check_xml_size(package, types, read)
    for name in package.names:
        if name in read or parts.is_xml(name, types[name]):
            root = xml_reading.parse(package.read(name))
            if name in labels.drawings and root.tag != svg_pictures.ROOT:
                raise errors.RefusedError(*refusals.PICTURE)
            # A relationships part too, as it can be linked to as content.
            xml_parts.check(name, root)
            relationship_uses.check(
                root,
                labels.used.get(name, {}),
                [labels.used[s] for s in labels.linkers.get(name, ())],
            )
            # Its links were read above.
            if name in wanted or not name.endswith(".rels"):
                left.read(name, root, has_fields=name in wanted)
            if name in wanted:
                kept[name] = root
    return [kept[name] for name in field_parts]


def _refuse_pdfs(package: archive.Archive) -> None:
    """Refuses a document with a PDF among its parts.

    Raises:
        errors.RefusedError: A part is a PDF.
    """
    for name in package.names:
        if pictures.is_pdf(package.start(name, pictures.START_BYTES)):
            raise errors.RefusedError(*refusals.PICTURE)


def _field_parts(
    package: archive.Archive, left: left_reading.Reading
) -> list[etree._Element]:
    """Checks a package's parts.

    Returns:
        The roots of the parts that can hold fields.

    Raises:
        errors.RefusedError: The package cannot be used.
    """
    types = parts.content_types(package)
    part_types.check(types)
    main = parts.main_part(package, types)
    names = parts.field_part_names(package, main)
    found = _check_parts(package, types, names, left)
    if found[0].tag != f"{markup.WORD}document":
        raise errors.RefusedError(*refusals.NOT_WORD)
    return found


def open_package(
    data: bytes, left: left_reading.Reading | None = None
) -> list[etree._Element]:
    """Checks a package and returns the parts that can hold fields.

    Args:
        data: The uploaded file.
        left: Takes in the names that stay as they are.

    Returns:
        The roots of the body, headers, footers, footnotes and endnotes.

    Raises:
        errors.RefusedError: The file cannot be used.
        OSError: The process may not do what this needs, such as open a file.
    """
    # Older Word files and password-protected files are not zip files.
    if not data.startswith(b"PK\x03\x04"):
        raise errors.RefusedError(*refusals.NOT_WORD)
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zipped:
            package = archive.Archive(zipped)
            package.verify()
            _refuse_pdfs(package)
            found = left or left_reading.Reading()
            return _field_parts(package, found)
    except (
        zipfile.BadZipFile,
        zlib.error,
        struct.error,
        EOFError,
        NotImplementedError,
        ValueError,
    ) as error:
        raise errors.RefusedError(*refusals.DAMAGED) from error
    except OSError as error:
        if error.errno == errno.ENOMEM:
            raise errors.RefusedError(*refusals.TOO_LARGE) from error
        # The process's own limits and filter say nothing about the file.
        if error.errno in (errno.EMFILE, errno.ENFILE, errno.EPERM):
            raise
        raise errors.RefusedError(*refusals.DAMAGED) from error
