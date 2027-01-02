"""Writes a filled copy of a package, as an ordinary .docx."""

from collections.abc import Mapping
import io
import zipfile

from lxml import etree

from app.word import markup
from app.word import media_types
from app.word.fields import date_styles
from app.word.filling import as_uploaded
from app.word.filling import boxes
from app.word.filling import document
from app.word.filling import order as orders
from app.word.filling import pdf_symbols
from app.word.package import archive
from app.word.package import parts
from app.word.package import xml_reading

_TYPES = "[content_types].xml"
_TEMPLATE_LINK = f"{markup.OFFICE_RELATIONSHIPS}/attachedTemplate"


def _parse(package: archive.Archive, name: str) -> etree._Element:
    return xml_reading.parse(package.read(name))


def _detach_templates(
    package: archive.Archive,
) -> dict[str, etree._Element]:
    """Removes every link to an attached template.

    Returns:
        The root of each part that changed, by its name.
    """
    changed: dict[str, etree._Element] = {}
    for name in package.names:
        if not name.endswith(".rels"):
            continue
        root = _parse(package, name)
        links = [
            node
            for node in parts.relationship_elements(root)
            if node.get("Type") == _TEMPLATE_LINK
        ]
        if not links:
            continue
        for node in links:
            root.remove(node)
        changed[name] = root
        source = parts.source_of(name)
        if source in package.names:
            settings = _parse(package, source)
            for node in settings.findall(f"{markup.WORD}attachedTemplate"):
                settings.remove(node)
                changed[source] = settings
    return changed


def _as_document(package: archive.Archive) -> etree._Element:
    """Declares a template's main part as that of a document.

    Returns:
        The changed content type list.
    """
    root = _parse(package, _TYPES)
    document_type, template_type = media_types.MAIN_PARTS
    for node in root:
        if node.get("ContentType", "").lower() == template_type:
            node.set("ContentType", document_type)
    return root


def _changed_parts(
    package: archive.Archive, content: bytes, order: orders.Order
) -> dict[str, etree._Element]:
    """Fills the document and makes it an ordinary one.

    Returns:
        The root of each part that changed, by its lower-case name.
    """
    types = parts.content_types(package)
    main = parts.main_part(package, types)
    roots = {
        name: _parse(package, name)
        for name in parts.field_part_names(package, main)
    }
    language = date_styles.document_language(content)
    if order.as_uploaded:
        filled = boxes.draw(roots, language) | as_uploaded.freeze(roots)
    else:
        filled = document.fill(roots, order, language)
    if order.for_pdf:
        filled |= pdf_symbols.prepare(roots)
    changed = {name: roots[name] for name in filled}
    changed |= _detach_templates(package)
    if types[main] == media_types.MAIN_PARTS[1]:
        changed[_TYPES] = _as_document(package)
    return changed


def _write(
    zipped: zipfile.ZipFile,
    package: archive.Archive,
    changed: Mapping[str, etree._Element],
) -> bytes:
    """Writes the entries in their order, with their names and times.

    Returns:
        The new package.
    """
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as output:
        for entry in zipped.infolist():
            name = entry.filename.lower()
            copied = zipfile.ZipInfo(entry.filename, entry.date_time)
            copied.compress_type = zipfile.ZIP_DEFLATED
            if name not in changed:
                output.writestr(copied, package.read(name))
                continue
            # Written as it is made, so the XML is never held as a whole.
            with output.open(copied, "w") as stream:
                changed[name].getroottree().write(
                    stream,
                    encoding="UTF-8",
                    xml_declaration=True,
                    standalone=True,
                )
    return buffer.getvalue()


def fill(content: bytes, order: orders.Order) -> bytes:
    """Fills a document that has passed the upload checks.

    Args:
        content: The stored file.
        order: What to write.

    Returns:
        The filled file.
    """
    with zipfile.ZipFile(io.BytesIO(content)) as zipped:
        package = archive.Archive(zipped)
        changed = _changed_parts(package, content, order)
        return _write(zipped, package, changed)
