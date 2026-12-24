"""Opens uploaded Word packages and refuses unsafe or damaged ones."""

from collections.abc import Collection, Iterable, Iterator, Mapping
import errno
import io
import posixpath
import re
import struct
import urllib.parse
from xml.parsers import expat
import zipfile
import zlib

from lxml import etree

from app import api_models
from app import errors

_RELS = "{http://schemas.openxmlformats.org/package/2006/relationships}"
_OFFICE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"
_TYPES = "{http://schemas.openxmlformats.org/package/2006/content-types}"
_DOCUMENT = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_WORD = "application/vnd.openxmlformats-officedocument.wordprocessingml."
_MAIN_TYPES = (f"{_WORD}document.main+xml", f"{_WORD}template.main+xml")
MAX_ENTRIES = 2_000
MAX_EXPANDED_BYTES = 100 * 1024 * 1024
MAX_XML_BYTES = 20 * 1024 * 1024
_OLE_ELEMENT = "{urn:schemas-microsoft-com:office:office}OLEObject"
_EMBEDDED = ("/oleobject", "/control", "/activexcontrolbinary", "/afchunk")
_ALLOWED_LINKS = (f"{_OFFICE}hyperlink", f"{_OFFICE}attachedTemplate")
_CHART_TYPES = (
    "application/vnd.openxmlformats-officedocument.drawingml.chart+xml",
    "application/vnd.ms-office.chartex+xml",
)
_FETCHING_CODE = re.compile(
    r"\s*(DDEAUTO|DDE|DATABASE|IMPORT|INCLUDE|INCLUDEPICTURE|INCLUDETEXT|"
    r"LINK|RD)(?![A-Z])",
    re.IGNORECASE,
)
_CHUNK_BYTES = 64 * 1024
# The relationship types that hold fields, in the order they are read.
_FIELD_PARTS = tuple(
    _OFFICE + name for name in ("header", "footer", "footnotes", "endnotes")
)


# Each refusal is a code and what the client should do.
_NOT_WORD = (
    api_models.ErrorCode.NOT_WORD_DOCUMENT,
    (
        "This is not a Word document that can be used. Save it in Word as a "
        ".docx or .dotx file, without a password and not as Strict Open XML, "
        "then upload it."
    ),
)
_DAMAGED = (
    api_models.ErrorCode.DAMAGED_FILE,
    (
        "The file is damaged. Open it in Word, save it again as a new file, "
        "then upload that file."
    ),
)
TOO_LARGE = (
    api_models.ErrorCode.CONTENTS_TOO_LARGE,
    (
        "The document holds too much. Make it smaller, for example by "
        "removing pages or pictures, then upload it again."
    ),
)
_MACROS = (
    api_models.ErrorCode.CONTAINS_MACROS,
    (
        "The document contains macros. Save it in Word as a .docx or .dotx "
        "file, which leaves macros out, then upload it."
    ),
)
_UNSAFE = (
    api_models.ErrorCode.UNSAFE_CONTENT,
    (
        "The document holds embedded or linked content that is not allowed, "
        "such as embedded objects, linked pictures or fields that fetch "
        "files. Remove it in Word, then upload the document again."
    ),
)


class _TypeDeclaredError(Exception):
    """Stops reading at a type declaration."""


def _stop(*_: object) -> None:
    raise _TypeDeclaredError


def _declares_type(data: bytes) -> bool:
    """Looks for a type declaration in XML that may not parse as a whole.

    Returns:
        True if the XML declares a type.
    """
    parser = expat.ParserCreate()
    parser.StartDoctypeDeclHandler = _stop
    try:
        parser.Parse(data, True)
    except _TypeDeclaredError:
        return True
    except expat.ExpatError, LookupError, ValueError:
        return False
    return False


def _parse(data: bytes) -> etree._Element:
    """Parses one XML part without reading anything outside it.

    Returns:
        The part's root element.

    Raises:
        errors.RefusedError: The part is not XML, declares a type or is beyond
            the parser's limits.
    """
    parser = etree.XMLParser(
        resolve_entities=False, no_network=True, load_dtd=False
    )
    try:
        root = etree.fromstring(data, parser)
    except etree.XMLSyntaxError as error:
        if error.code == etree.ErrorTypes.ERR_NO_MEMORY:
            raise errors.RefusedError(*TOO_LARGE) from error
        if _declares_type(data):
            raise errors.RefusedError(*_UNSAFE) from error
        if error.code == etree.ErrorTypes.ERR_RESOURCE_LIMIT:
            raise errors.RefusedError(*TOO_LARGE) from error
        raise errors.RefusedError(*_DAMAGED) from error
    if root.getroottree().docinfo.doctype:
        raise errors.RefusedError(*_UNSAFE)
    return root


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
    return name.endswith((".xml", ".rels", ".vml")) or content_type.endswith(
        "xml"
    )


def _check_relationship(node: etree._Element) -> None:
    """Refuses a relationship to active or outside content.

    Raises:
        errors.RefusedError: The relationship is not allowed.
    """
    kind = node.get("Type", "").lower()
    if kind.endswith("/vbaproject"):
        raise errors.RefusedError(*_MACROS)
    external = node.get("TargetMode", "").lower() == "external"
    if kind.endswith(_EMBEDDED) or (
        external and node.get("Type") not in _ALLOWED_LINKS
    ):
        raise errors.RefusedError(*_UNSAFE)


def _field_codes(root: etree._Element) -> Iterator[str]:
    """Yields the instruction of every Word field in a part.

    A complex field spreads its instruction over several elements, and fields
    nest, so each open field collects its own text.
    """
    open_fields: list[list[str]] = []
    for node in root.iter(
        f"{_DOCUMENT}fldSimple",
        f"{_DOCUMENT}fldChar",
        f"{_DOCUMENT}instrText",
        f"{_DOCUMENT}delInstrText",
    ):
        if node.tag == f"{_DOCUMENT}fldSimple":
            yield node.get(f"{_DOCUMENT}instr", "")
        elif node.tag != f"{_DOCUMENT}fldChar":
            if open_fields:
                open_fields[-1].append(node.text or "")
        elif node.get(f"{_DOCUMENT}fldCharType") == "begin":
            open_fields.append([])
        elif node.get(f"{_DOCUMENT}fldCharType") == "end" and open_fields:
            yield "".join(open_fields.pop())
    for pieces in open_fields:
        yield "".join(pieces)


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
    for node in root.iter(f"{_RELS}Relationship"):
        _check_relationship(node)
        if not node.get("Type", "").lower().endswith("/package"):
            continue
        if source_type not in _CHART_TYPES:
            raise errors.RefusedError(*_UNSAFE)
        yield node.get("Target", "")


class _Package:
    """Reads the parts of one archive by their case-insensitive names."""

    def __init__(self, archive: zipfile.ZipFile) -> None:
        """Checks the archive's list of entries before reading any of them.

        Raises:
            errors.RefusedError: The entries cannot be accepted.
        """
        self._archive = archive
        self._workbooks: set[str] = set()
        entries = archive.infolist()
        if (
            len(entries) > MAX_ENTRIES
            or sum(entry.file_size for entry in entries) > MAX_EXPANDED_BYTES
        ):
            raise errors.RefusedError(*TOO_LARGE)
        self._entries = {entry.filename.lower(): entry for entry in entries}
        if len(self._entries) != len(entries):
            raise errors.RefusedError(*_DAMAGED)
        if any(entry.flag_bits & 1 for entry in entries):
            raise errors.RefusedError(*_NOT_WORD)
        methods = (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
        if any(entry.compress_type not in methods for entry in entries):
            raise errors.RefusedError(*_DAMAGED)

    def _chunks(self, name: str) -> Iterator[bytes]:
        """Yields an entry's content, verifying its size and checksum.

        Reading in chunks bounds what one call expands, whatever size the
        entry declares.

        Raises:
            errors.RefusedError: The entry is not the size it declares.
        """
        entry = self._entries[name]
        size = 0
        with self._archive.open(entry) as source:
            while chunk := source.read(_CHUNK_BYTES):
                size += len(chunk)
                yield chunk
        if size != entry.file_size:
            raise errors.RefusedError(*_DAMAGED)

    def _read(self, name: str) -> bytes:
        """Reads a whole entry.

        Returns:
            The entry's content.

        Raises:
            errors.RefusedError: The entry is missing or damaged.
        """
        if name not in self._entries:
            raise errors.RefusedError(*_DAMAGED)
        return b"".join(self._chunks(name))

    def verify(self) -> None:
        """Reads every entry once, to find damage."""
        for name in self._entries:
            for _ in self._chunks(name):
                pass

    def _xml(self, name: str) -> etree._Element:
        return _parse(self._read(name))

    def _content_types(self) -> dict[str, str]:
        """Reads the content type list.

        Returns:
            The lower-case declared type of each part.

        Raises:
            errors.RefusedError: The list is missing or cannot be accepted.
        """
        if "[content_types].xml" not in self._entries:
            raise errors.RefusedError(*_NOT_WORD)
        if self._entries["[content_types].xml"].file_size > MAX_XML_BYTES:
            raise errors.RefusedError(*TOO_LARGE)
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
        if self._entries[name].file_size > MAX_XML_BYTES:
            raise errors.RefusedError(*TOO_LARGE)
        return [
            (node.get("Type", ""), node.get("Target", ""))
            for node in self._xml(name).iter(f"{_RELS}Relationship")
        ]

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
            if name in field_parts or _is_xml(name, types[name])
        )
        if total > MAX_XML_BYTES:
            raise errors.RefusedError(*TOO_LARGE)

    def _check_types(self, types: Mapping[str, str]) -> None:
        """Refuses macros and embedded objects by part name and type.

        Raises:
            errors.RefusedError: The package declares either one.
        """
        # Each distinct type is searched once, however many parts share it.
        kinds = set(types.values())
        if any(
            name.endswith(("vbaproject.bin", "vbadata.xml")) for name in types
        ) or any("macroenabled" in kind or "vba" in kind for kind in kinds):
            raise errors.RefusedError(*_MACROS)
        if any("oleobject" in kind or "activex" in kind for kind in kinds):
            raise errors.RefusedError(*_UNSAFE)

    def _check_workbook(self, name: str) -> None:
        """Accepts only an ordinary workbook as an embedded package.

        Each workbook is opened once, however many charts link to it.

        Raises:
            errors.RefusedError: The embedded package is anything else.
        """
        if name.endswith((".xlsm", ".xlsb", ".xltm")):
            raise errors.RefusedError(*_MACROS)
        if not name.endswith(".xlsx") or name not in self._entries:
            raise errors.RefusedError(*_UNSAFE)
        if name in self._workbooks:
            return
        self._workbooks.add(name)
        try:
            with zipfile.ZipFile(io.BytesIO(self._read(name))) as workbook:
                members = workbook.namelist()
        except (zipfile.BadZipFile, ValueError) as error:
            raise errors.RefusedError(*_UNSAFE) from error
        if any(m.lower().endswith("vbaproject.bin") for m in members):
            raise errors.RefusedError(*_MACROS)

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
            for workbook in _part_names(source, targets):
                self._check_workbook(workbook)
        elif next(root.iter(_OLE_ELEMENT), None) is not None or any(
            _FETCHING_CODE.match(code) for code in _field_codes(root)
        ):
            raise errors.RefusedError(*_UNSAFE)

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
            if name in wanted or _is_xml(name, types[name]):
                root = self._xml(name)
                self._check_part(name, root, types)
                if name in wanted:
                    kept[name] = root
        return [kept[name] for name in field_parts]

    def _field_part_names(self, main: str) -> list[str]:
        """Lists the parts that can hold fields.

        Args:
            main: The main part's name.

        Returns:
            The main part, then each part it links to, once, in reading order.

        Raises:
            errors.RefusedError: A linked part is missing.
        """
        relationships = self._targets(main)
        linked: dict[str, int] = {}
        for order, wanted in enumerate(_FIELD_PARTS):
            targets = (
                target for kind, target in relationships if kind == wanted
            )
            for name in _part_names(main, targets):
                if name not in self._entries:
                    raise errors.RefusedError(*_DAMAGED)
                linked.setdefault(name, order)
        linked.pop(main, None)
        ordered = sorted(linked, key=lambda n: (linked[n], len(n), n))
        return [main, *ordered]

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
            if kind == f"{_OFFICE}officeDocument"
        )
        main = next(_part_names("", documents), None)
        if main is None:
            raise errors.RefusedError(*_NOT_WORD)
        if main not in self._entries:
            raise errors.RefusedError(*_DAMAGED)
        if types[main] not in _MAIN_TYPES:
            raise errors.RefusedError(*_NOT_WORD)
        found = self._check_parts(types, self._field_part_names(main))
        if found[0].tag != f"{_DOCUMENT}document":
            raise errors.RefusedError(*_NOT_WORD)
        return found


def open_package(data: bytes) -> list[etree._Element]:
    """Checks a package and returns the parts that can hold fields.

    Args:
        data: The uploaded file.

    Returns:
        The roots of the body, headers, footers, footnotes and endnotes.

    Raises:
        errors.RefusedError: The file cannot be used.
    """
    # Older Word files and password-protected files are not zip files.
    if not data.startswith(b"PK\x03\x04"):
        raise errors.RefusedError(*_NOT_WORD)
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
        raise errors.RefusedError(*_DAMAGED) from error
    except OSError as error:
        if error.errno == errno.ENOMEM:
            raise errors.RefusedError(*TOO_LARGE) from error
        # The process's own limit says nothing about the file.
        if error.errno in (errno.EMFILE, errno.ENFILE):
            raise
        raise errors.RefusedError(*_DAMAGED) from error
