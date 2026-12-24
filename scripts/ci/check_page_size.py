"""Fail when the built page grows past its size limit.

Pass the folder that the frontend build wrote.

    python3 scripts/ci/check_page_size.py frontend/dist
"""

import gzip
import pathlib
import sys

# Compressed JavaScript and CSS. Raise it only with a reason.
LIMIT_BYTES = 185_000


def _compressed_size(paths: list[pathlib.Path]) -> int:
    """Adds up the files as a server would send them.

    Returns:
        The total size in bytes, with each file compressed on its own.
    """
    return sum(len(gzip.compress(path.read_bytes())) for path in paths)


def main() -> int:
    """Measure the build named on the command line.

    Returns:
        Zero within the limit, one over it or with nothing to measure.
    """
    build = pathlib.Path(sys.argv[1])
    page = [path for path in build.rglob("*") if path.suffix in {".js", ".css"}]
    if not page:
        print(f"No JavaScript or CSS in {build}", file=sys.stderr)
        return 1
    size = _compressed_size(page)
    report = (
        f"Page size: {size / 1000:.1f} kB of compressed JavaScript and CSS. "
        f"The limit is {LIMIT_BYTES / 1000:.1f} kB."
    )
    if size > LIMIT_BYTES:
        print(report, file=sys.stderr)
        return 1
    print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
