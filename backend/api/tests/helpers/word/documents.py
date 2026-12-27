"""Builds small Word packages for tests from XML snippets."""

from collections.abc import Mapping
import io
import zipfile

WORD = "application/vnd.openxmlformats-officedocument.wordprocessingml."
MAIN = f"{WORD}document.main+xml"
TEMPLATE_MAIN = f"{WORD}template.main+xml"
OFFICE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"
NAMESPACES = " ".join(
    f'xmlns:{prefix}="{uri}"'
    for prefix, uri in (
        ("w", "http://schemas.openxmlformats.org/wordprocessingml/2006/main"),
        ("w14", "http://schemas.microsoft.com/office/word/2010/wordml"),
        ("w15", "http://schemas.microsoft.com/office/word/2012/wordml"),
        ("mc", "http://schemas.openxmlformats.org/markup-compatibility/2006"),
        ("o", "urn:schemas-microsoft-com:office:office"),
    )
)


def part(root: str, content: str) -> str:
    """Wraps content in a WordprocessingML root element.

    Returns:
        The part's XML.
    """
    return f"<w:{root} {NAMESPACES}>{content}</w:{root}>"


def paragraph(*runs: str) -> str:
    """Builds a paragraph with one run for each string.

    Returns:
        The paragraph's XML.
    """
    text = "".join(f"<w:r><w:t>{run}</w:t></w:r>" for run in runs)
    return f"<w:p>{text}</w:p>"


def relationships(*targets: tuple[str, str] | tuple[str, str, str]) -> str:
    """Builds a relationships part from type, target and optional mode.

    Returns:
        The part's XML.
    """
    items = ""
    for number, (kind, target, *mode) in enumerate(targets):
        uri = kind if "://" in kind else OFFICE + kind
        extra = f' TargetMode="{mode[0]}"' if mode else ""
        items += (
            f'<Relationship Id="r{number}" Type="{uri}" '
            f'Target="{target}"{extra}/>'
        )
    return (
        '<Relationships xmlns="http://schemas.openxmlformats.org/'
        f'package/2006/relationships">{items}</Relationships>'
    )


def content_types(overrides: Mapping[str, str]) -> str:
    """Builds the content type list.

    Returns:
        The part's XML.
    """
    items = "".join(
        f'<Override PartName="/{name}" ContentType="{kind}"/>'
        for name, kind in overrides.items()
    )
    return (
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/'
        'content-types"><Default Extension="xml" '
        'ContentType="application/xml"/>'
        f"{items}</Types>"
    )


def archive(
    parts: Mapping[str, str | bytes], compression: int = zipfile.ZIP_DEFLATED
) -> bytes:
    """Zips the named parts.

    Returns:
        The archive's bytes.
    """
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression) as output:
        for name, content in parts.items():
            output.writestr(name, content)
    return buffer.getvalue()


def docx(
    body: str = "<w:p/>",
    parts: Mapping[str, str | bytes] | None = None,
    links: tuple[tuple[str, str] | tuple[str, str, str], ...] = (),
    types: Mapping[str, str] | None = None,
    main_type: str = MAIN,
    compression: int = zipfile.ZIP_DEFLATED,
) -> bytes:
    """Builds a Word package.

    Args:
        body: The XML inside the document's body.
        parts: Extra parts by name, which replace the standard ones.
        links: Relationships of the main part.
        types: Extra content types by part name.
        main_type: The main part's content type.
        compression: The zip compression method.

    Returns:
        The package's bytes.
    """
    members: dict[str, str | bytes] = {
        "[Content_Types].xml": content_types(
            {"word/document.xml": main_type, **(types or {})}
        ),
        "_rels/.rels": relationships(("officeDocument", "word/document.xml")),
        "word/document.xml": part("document", f"<w:body>{body}</w:body>"),
    }
    if links:
        members["word/_rels/document.xml.rels"] = relationships(*links)
    members.update(parts or {})
    return archive(members, compression)


def patch_entry(data: bytes, name: str, offset: int, value: bytes) -> bytes:
    """Overwrites part of one entry's central directory record.

    Returns:
        The changed archive.
    """
    patched = bytearray(data)
    start = data.index(b"PK\x01\x02")
    while patched[start + 46 : start + 46 + len(name)] != name.encode():
        start = data.index(b"PK\x01\x02", start + 4)
    patched[start + offset : start + offset + len(value)] = value
    return bytes(patched)


def control(
    kind: str = "",
    content: str | None = None,
    tag: str = "",
    title: str = "",
    lock: str = "",
) -> str:
    """Builds a content control.

    Args:
        kind: The XML that sets the control's type; empty means rich text.
        content: The XML inside the control.
        tag: The control's tag.
        title: The control's title.
        lock: The control's lock setting.

    Returns:
        The control's XML.
    """
    properties = "".join(
        f'<w:{name} w:val="{value}"/>'
        for name, value in (("alias", title), ("tag", tag), ("lock", lock))
        if value
    )
    if content is None:
        content = paragraph_run("\u2610" if "w14:checkbox" in kind else "shown")
    return (
        f"<w:sdt><w:sdtPr>{properties}{kind}</w:sdtPr>"
        f"<w:sdtContent>{content}</w:sdtContent></w:sdt>"
    )


def paragraph_run(text: str) -> str:
    """Builds one run of text.

    Returns:
        The run's XML.
    """
    return f"<w:r><w:t>{text}</w:t></w:r>"


def choices(element: str, *items: tuple[str, str]) -> str:
    """Builds a dropdown or combo box type from display text and value pairs.

    Returns:
        The type's XML.
    """
    listed = "".join(
        f'<w:listItem w:displayText="{label}" w:value="{value}"/>'
        for label, value in items
    )
    return f"<w:{element}>{listed}</w:{element}>"


TEXT = "<w:text/>"
CHECKBOX = "<w14:checkbox/>"
DATE = '<w:date><w:dateFormat w:val="d MMMM yyyy"/></w:date>'
