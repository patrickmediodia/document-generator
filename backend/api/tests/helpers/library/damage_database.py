"""Damages a database as a failing disk does: one bit, or one older page."""

import contextlib
import pathlib

import stores


def _size_of_a_page(directory: pathlib.Path) -> int:
    ((size,),) = stores.query(directory, "PRAGMA page_size")
    assert isinstance(size, int)
    return size


def objects(directory: pathlib.Path) -> dict[str, list[int]]:
    """Finds where each table and index is.

    Returns:
        The numbers of its pages, counted from 1, by its name.
    """
    found: dict[str, list[int]] = {}
    for name, number in stores.query(
        directory, "SELECT name, pageno FROM dbstat ORDER BY name, pageno"
    ):
        assert isinstance(number, int)
        found.setdefault(str(name), []).append(number)
    return found


def page(directory: pathlib.Path, number: int) -> bytes:
    """Reads one page.

    Returns:
        Its bytes.
    """
    size = _size_of_a_page(directory)
    content = (directory / "templates.sqlite3").read_bytes()
    return content[(number - 1) * size : number * size]


def put_page(directory: pathlib.Path, number: int, content: bytes) -> None:
    """Writes one page, as if a later write of it was lost."""
    with (directory / "templates.sqlite3").open("r+b") as database:
        database.seek((number - 1) * len(content))
        database.write(content)


def flip(content: bytes, bit: int) -> bytes:
    """Changes one bit.

    Returns:
        The content with that bit changed.
    """
    changed = bytearray(content)
    changed[bit // 8] ^= 1 << bit % 8
    return bytes(changed)


def spoil_index(directory: pathlib.Path, sha256: str) -> None:
    """Changes one bit in the index that says which template has a file.

    Raises:
        LookupError: The index does not have the file.
    """
    for number in objects(directory)["versions_sha256"]:
        content = page(directory, number)
        with contextlib.suppress(ValueError):
            place = content.index(sha256.encode()) + 20
            put_page(directory, number, flip(content, place * 8 + 2))
            return
    raise LookupError(sha256)
