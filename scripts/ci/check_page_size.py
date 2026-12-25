"""Fail when the built page grows past its size limits.

What the browser loads when the app first opens has one limit, and each part
that loads later has its own. Vite's manifest says which files load together.

Pass the folder that the frontend build wrote.

    python3 scripts/ci/check_page_size.py frontend/dist
"""

import gzip
import json
import pathlib
import re
import sys
import typing

# Compressed JavaScript and CSS. Raise them only with a reason.
FIRST_LOAD_LIMIT_BYTES = 185_000
LATER_PART_LIMIT_BYTES = 30_000

_NAMED_BY_PAGE = re.compile(r'(?:src|href)="/([^"]+\.(?:js|css))"')


# What the manifest says about one file of the build. The keys are Vite's own.
_Chunk = typing.TypedDict(
    "_Chunk",
    {
        "file": str,
        "imports": typing.NotRequired[list[str]],
        "css": typing.NotRequired[list[str]],
        "isEntry": typing.NotRequired[bool],
        "isDynamicEntry": typing.NotRequired[bool],
    },
)


def _loaded_with(manifest: dict[str, _Chunk], start: str) -> set[str]:
    """Follows static imports, which the browser loads together.

    Returns:
        The files of the chunk and of everything it imports.
    """
    files: set[str] = set()
    waiting = [start]
    seen: set[str] = set()
    while waiting:
        key = waiting.pop()
        if key not in seen:
            seen.add(key)
            chunk = manifest[key]
            files.update([chunk["file"], *chunk.get("css", [])])
            waiting.extend(chunk.get("imports", []))
    return files


def _first_load(page: str, manifest: dict[str, _Chunk]) -> set[str]:
    """Finds what opening the app loads.

    Returns:
        The files that index.html names, and all that its entries import.
    """
    files = set(_NAMED_BY_PAGE.findall(page))
    for key, chunk in manifest.items():
        if chunk.get("isEntry"):
            files |= _loaded_with(manifest, key)
    return files


def _later_parts(
    manifest: dict[str, _Chunk], first: set[str]
) -> dict[str, set[str]]:
    """Finds what each part that loads later adds to the first load.

    Returns:
        The added files of every part, by the name of the part's source.
    """
    return {
        key: _loaded_with(manifest, key) - first
        for key, chunk in sorted(manifest.items())
        if chunk.get("isDynamicEntry")
    }


def _within(
    build: pathlib.Path, name: str, files: set[str], limit: int
) -> bool:
    """Prints the size of the files as a server would send them.

    Returns:
        Whether their total, each compressed on its own, is within the limit.
    """
    size = sum(
        len(gzip.compress((build / file).read_bytes())) for file in files
    )
    fits = size <= limit
    print(
        f"{name}: {size / 1000:.1f} kB of compressed JavaScript and CSS. "
        f"The limit is {limit / 1000:.1f} kB.",
        file=sys.stdout if fits else sys.stderr,
    )
    return fits


def main() -> int:
    """Measure the build named on the command line.

    Returns:
        Zero with everything counted and within its limit, otherwise one.
    """
    build = pathlib.Path(sys.argv[1])
    index = build / "index.html"
    listing = build / ".vite" / "manifest.json"
    for needed in (index, listing):
        if not needed.is_file():
            print(f"No {needed}, so nothing was measured", file=sys.stderr)
            return 1

    manifest: dict[str, _Chunk] = json.loads(listing.read_bytes())
    first = _first_load(index.read_text(encoding="utf-8"), manifest)
    parts = _later_parts(manifest, first)
    built = {
        path.relative_to(build).as_posix()
        for path in build.rglob("*")
        if path.suffix in {".js", ".css"}
    }
    uncounted = sorted(built - first.union(*parts.values()))
    for file in uncounted:
        print(f"{file} is in no part, so no limit counts it", file=sys.stderr)

    results = [_within(build, "First load", first, FIRST_LOAD_LIMIT_BYTES)]
    results += [
        _within(build, f"Loads later, {name}", files, LATER_PART_LIMIT_BYTES)
        for name, files in parts.items()
    ]
    return 0 if all(results) and not uncounted else 1


if __name__ == "__main__":
    sys.exit(main())
