"""Opens uploaded Word packages and refuses unsafe or damaged ones."""

from collections.abc import Collection, Iterator, Mapping
import errno
import io
import posixpath
import struct
import zipfile
import zlib

from lxml import etree

from app import errors
from app.word import markup
from app.word import media_types
from app.word import parts
from app.word import refusals
from app.word import xml_reading
from app.word.rules import part_types
from app.word.rules import relationships
from app.word.rules import workbooks
from app.word.rules import xml_parts

_CHART_TYPES = (
    "application/vnd.openxmlformats-officedocument.drawingml.chart+xml",
    "application/vnd.ms-office.chartex+xml",
)


def _workbook_targets(
    root: etree._Element, source_type: str | None
) -> Iterator[str]:
    """Checks each relationship of a part.

    Args:
        root: The relationships part.
        source_type: The content type of the part they belong to.

    Yields:
        The target of each embedded package.

    Raises:
        errors.RefusedError: A relationship is not allowed.
    """
    for node in root.iter(f"{parts._RELS}Relationship"):
        relationships.check(node)
        if not node.get("Type", "").lower().endswith("/package"):
            continue
        if source_type not in _CHART_TYPES:
            raise errors.RefusedError(*refusals.NOT_A_CHART_WORKBOOK)
        yield node.get("Target", "")


class _Package(parts.Parts, part_types.PartTypes):
    """Checks one package."""

    def __init__(self, archive: zipfile.ZipFile) -> None:
        """Lists the entries, and starts with no workbook checked."""
        super().__init__(archive)
        self._workbooks: set[str] = set()

    def _check_xml_size(
        self, types: Mapping[str, str], field_parts: Collection[str]
    ) -> None:
        """Limits the XML of the whole document.

        Raises:
            errors.RefusedError: The XML parts are too large together.
        """
        total = sum(
            entry.file_size
            for name, entry in self._entries.items()
            if name in field_parts or parts._is_xml(name, types[name])
        )
        if total > xml_reading.MAX_XML_BYTES:
            raise errors.RefusedError(*refusals.TOO_LARGE)

    def _check_workbook(self, name: str) -> None:
        """Accepts only an ordinary workbook as an embedded package.

        Each workbook is opened once, however many charts link to it.

        Raises:
            errors.RefusedError: The embedded package is anything else.
        """
        if name.endswith((".xlsm", ".xlsb", ".xltm")):
            raise errors.RefusedError(*refusals.MACROS)
        if not name.endswith(".xlsx") or name not in self._entries:
            raise errors.RefusedError(*refusals.NOT_A_CHART_WORKBOOK)
        if name in self._workbooks:
            return
        self._workbooks.add(name)
        try:
            with zipfile.ZipFile(io.BytesIO(self._read(name))) as archive:
                workbooks.Workbook(archive).check_as_workbook()
        except (zipfile.BadZipFile, ValueError) as error:
            raise errors.RefusedError(*refusals.NOT_A_CHART_WORKBOOK) from error

    def _check_part(
        self, name: str, root: etree._Element, types: Mapping[str, str]
    ) -> None:
        """Checks what one XML part refers to and what its fields do.

        Raises:
            errors.RefusedError: The part holds content that is not allowed.
        """
        if name.endswith(".rels"):
            folder, base = posixpath.split(name)
            source = posixpath.join(
                posixpath.dirname(folder), base.removesuffix(".rels")
            )
            targets = _workbook_targets(root, types.get(source))
            for workbook in parts._part_names(source, targets):
                self._check_workbook(workbook)
        else:
            xml_parts.check(name, root)

    def _check_parts(
        self, types: Mapping[str, str], field_parts: Collection[str]
    ) -> list[etree._Element]:
        """Parses and checks every XML part.

        Args:
            types: The content type of each part.
            field_parts: The parts that hold fields, in the order they are read.

        Returns:
            The roots of the parts that hold fields, which are the only ones
            kept in memory.
        """
        wanted = set(field_parts)
        self._check_xml_size(types, wanted)
        kept: dict[str, etree._Element] = {}
        for name in self._entries:
            if name in wanted or parts._is_xml(name, types[name]):
                root = self._xml(name)
                self._check_part(name, root, types)
                if name in wanted:
                    kept[name] = root
        return [kept[name] for name in field_parts]

    def field_parts(self) -> list[etree._Element]:
        """Checks the package.

        Returns:
            The roots of the parts that can hold fields.

        Raises:
            errors.RefusedError: The package cannot be used.
        """
        types = self._content_types()
        self._check_types(types)
        documents = (
            target
            for kind, target in self._targets("")
            if kind == f"{parts._OFFICE}officeDocument"
        )
        main = next(parts._part_names("", documents), None)
        if main is None:
            raise errors.RefusedError(*refusals.NOT_WORD)
        if main not in self._entries:
            raise errors.RefusedError(*refusals.DAMAGED)
        if types[main] not in media_types.MAIN_PARTS:
            raise errors.RefusedError(*refusals.NOT_WORD)
        found = self._check_parts(types, self._field_part_names(main))
        if found[0].tag != f"{markup.WORD}document":
            raise errors.RefusedError(*refusals.NOT_WORD)
        return found


def open_package(data: bytes) -> list[etree._Element]:
    """Checks a package and returns the parts that can hold fields.

    Args:
        data: The uploaded file.

    Returns:
        The roots of the body, headers, footers, footnotes and endnotes.

    Raises:
        errors.RefusedError: The file cannot be used.
        OSError: The process has too many open files.
    """
    # Older Word files and password-protected files are not zip files.
    if not data.startswith(b"PK\x03\x04"):
        raise errors.RefusedError(*refusals.NOT_WORD)
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            package = _Package(archive)
            package.verify()
            return package.field_parts()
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
        # The process's own limit says nothing about the file.
        if error.errno in (errno.EMFILE, errno.ENFILE):
            raise
        raise errors.RefusedError(*refusals.DAMAGED) from error
