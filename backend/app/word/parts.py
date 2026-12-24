"""Finds a package's parts: their types and what they link to."""

from collections.abc import Iterable, Iterator
import posixpath
import urllib.parse

from lxml import etree

from app import errors
from app.word import archive
from app.word import markup
from app.word import refusals
from app.word import xml_reading

_RELS = "{http://schemas.openxmlformats.org/package/2006/relationships}"
_OFFICE = f"{markup.OFFICE_RELATIONSHIPS}/"
_TYPES = "{http://schemas.openxmlformats.org/package/2006/content-types}"
# The relationship types that hold fields, in the order they are read.
_FIELD_PARTS = tuple(
    _OFFICE + name for name in ("header", "footer", "footnotes", "endnotes")
)


def _part_names(source: str, targets: Iterable[str]) -> Iterator[str]:
    """Finds the parts that relationships of one part point to.

    Targets that differ only in spelling are resolved once, because the
    source's name can be long and a target can be repeated many times.

    Yields:
        The lower-case name each distinct target points to.
    """
    folder = posixpath.join("/", posixpath.dirname(source))
    seen: set[str] = set()
    for target in targets:
        path = posixpath.normpath(urllib.parse.unquote(target)).lower()
        if path not in seen:
            seen.add(path)
            joined = posixpath.join(folder, path)
            yield posixpath.normpath(joined).lstrip("/").lower()


def _rels_name(source: str) -> str:
    folder, base = posixpath.split(source)
    return posixpath.join(folder, "_rels", f"{base}.rels")


def _is_xml(name: str, content_type: str) -> bool:
    return name.endswith(
        (".xml", ".rels", ".vml", ".svg")
    ) or content_type.endswith(("xml", "vmldrawing"))


class Parts(archive.Archive):
    """A package whose parts can be found."""

    def _xml(self, name: str) -> etree._Element:
        return xml_reading.parse(self._read(name))

    def _content_types(self) -> dict[str, str]:
        """Reads the content type list.

        Returns:
            The lower-case declared type of each part.

        Raises:
            errors.RefusedError: The list is missing or cannot be accepted.
        """
        if "[content_types].xml" not in self._entries:
            raise errors.RefusedError(*refusals.NOT_WORD)
        if (
            self._entries["[content_types].xml"].file_size
            > xml_reading.MAX_XML_BYTES
        ):
            raise errors.RefusedError(*refusals.TOO_LARGE)
        root = self._xml("[content_types].xml")
        defaults = {
            node.get("Extension", "").lower(): node.get(
                "ContentType", ""
            ).lower()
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
            name: overrides.get(name, defaults.get(name.rpartition(".")[2], ""))
            for name in self._entries
        }

    def _targets(self, source: str) -> list[tuple[str, str]]:
        """Reads the relationships of a part.

        Returns:
            The type and target of each relationship.

        Raises:
            errors.RefusedError: The relationships cannot be accepted.
        """
        name = _rels_name(source)
        if name not in self._entries:
            return []
        if self._entries[name].file_size > xml_reading.MAX_XML_BYTES:
            raise errors.RefusedError(*refusals.TOO_LARGE)
        return [
            (node.get("Type", ""), node.get("Target", ""))
            for node in self._xml(name).iter(f"{_RELS}Relationship")
        ]

    def _field_part_names(self, main: str) -> list[str]:
        """Lists the parts that can hold fields.

        Args:
            main: The main part's name.

        Returns:
            The main part, then each part it links to, once, in reading order.

        Raises:
            errors.RefusedError: A linked part is missing.
        """
        declared = self._targets(main)
        linked: dict[str, int] = {}
        for order, wanted in enumerate(_FIELD_PARTS):
            targets = (target for kind, target in declared if kind == wanted)
            for name in _part_names(main, targets):
                if name not in self._entries:
                    raise errors.RefusedError(*refusals.DAMAGED)
                linked.setdefault(name, order)
        linked.pop(main, None)
        ordered = sorted(linked, key=lambda n: (linked[n], len(n), n))
        return [main, *ordered]
