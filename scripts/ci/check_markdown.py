"""Check internal links and images in tracked project Markdown offline."""

import functools
import os
import pathlib
import stat
import subprocess
import sys
import unicodedata
import urllib.parse

import markdown_it
from markdown_it import token

_PARSER = markdown_it.MarkdownIt().enable("table")


def _mode(path: pathlib.Path) -> int:
    """Inspect a path without following symlinks.

    Returns:
        Its mode, or zero if it crosses a symbolic link.
    """
    for parent in reversed(path.parents):
        if not stat.S_ISDIR(parent.lstat().st_mode):
            return 0
    return path.lstat().st_mode


@functools.cache
def _read(path: pathlib.Path) -> tuple[set[str], list[tuple[str, bool]]]:
    """Parse a tracked Markdown file once per run.

    Returns:
        Its anchors and destinations paired with whether each is an image.

    Raises:
        OSError: If the path is not a regular file.
    """
    if not stat.S_ISREG(_mode(path)):
        raise OSError("expected a regular file")
    blocks = _PARSER.parse(path.read_text(encoding="utf-8"))
    links = [
        (
            str(child.attrGet("src" if child.type == "image" else "href")),
            child.type == "image",
        )
        for block in blocks
        for child in block.children or []
        if child.type in {"link_open", "image"}
    ]
    return _headings(blocks), links


def _slug(children: list[token.Token]) -> str:
    """Build a GitHub fragment from the visible heading.

    Returns:
        The lowercase slug before duplicate numbering.
    """
    text = "".join(
        child.content
        for child in children
        if child.type in {"text", "code_inline"}
    )
    return "".join(
        char
        for char in text.lower()
        if char in " -"
        or unicodedata.category(char).startswith(("L", "M", "N", "Pc"))
    ).replace(" ", "-")


def _headings(blocks: list[token.Token]) -> set[str]:
    """Collect heading anchors.

    Returns:
        Unique slugs, counting collisions with numbered headings.
    """
    counts: dict[str, int] = {}
    for index, block in enumerate(blocks):
        if block.type == "heading_open":
            base = _slug(blocks[index + 1].children or [])
            slug = base
            while slug in counts:
                counts[base] += 1
                slug = f"{base}-{counts[base]}"
            counts[slug] = 0
    return set(counts)


def _resolve(source: pathlib.Path, path: str) -> pathlib.Path | None:
    """Resolve a decoded repository path without consulting the filesystem.

    Returns:
        Its relative name, or None if it escapes the repository.
    """
    if not path:
        return source
    target = pathlib.Path() if path.startswith("/") else source.parent
    for part in path.split("/"):
        if part == "..":
            if target == target.parent:
                return None
            target = target.parent
        elif part:
            target /= part
    return target


def _valid(
    source: pathlib.Path,
    link: str,
    tracked: set[pathlib.Path],
    folders: set[pathlib.Path],
    *,
    image: bool,
) -> bool:
    """Check a single Markdown destination.

    Returns:
        Whether the destination exists or is external.
    """
    url = urllib.parse.urlsplit(link)
    if url.scheme or url.netloc:
        return True
    path = _resolve(source, urllib.parse.unquote(url.path))
    if path is None or (image and not url.path):
        return False
    if path in folders and not image:
        if not url.fragment:
            return stat.S_ISDIR(_mode(path))
        path /= "README.md"
    return _valid_file(path, url.fragment, tracked)


def _valid_file(
    path: pathlib.Path, fragment: str, tracked: set[pathlib.Path]
) -> bool:
    """Check a tracked file and any Markdown heading in it.

    Returns:
        Whether the file and requested heading exist.
    """
    if path not in tracked or not stat.S_ISREG(_mode(path)):
        return False
    if not fragment or path.suffix.lower() != ".md":
        return True
    headings, _ = _read(path)
    return urllib.parse.unquote(fragment) in headings


def main() -> int:
    """Check tracked working files from the repository root.

    Returns:
        Zero for success and one for any missing or unreadable destination.
    """
    files = subprocess.check_output(["git", "ls-files", "-z"])
    paths = {
        pathlib.Path(os.fsdecode(name)) for name in files.split(b"\0") if name
    }
    folders = {parent for path in paths for parent in path.parents}
    status = 0
    for path in sorted(paths):
        if path.suffix.lower() != ".md" or path.parts[0] == ".workflow-kit":
            continue
        try:
            _, links = _read(path)
        except (OSError, UnicodeError) as error:
            print(
                f"{path}: restore a readable UTF-8 file ({error})",
                file=sys.stderr,
            )
            status = 1
            continue
        for link, image in links:
            try:
                valid = _valid(path, link, paths, folders, image=image)
            except OSError, ValueError:
                valid = False
            if not valid:
                target = link or "(empty image destination)"
                print(
                    f"{path}: {target}: fix the path or heading,"
                    " or stage a readable target",
                    file=sys.stderr,
                )
                status = 1
    return status


if __name__ == "__main__":
    sys.exit(main())
