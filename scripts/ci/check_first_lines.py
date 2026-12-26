"""Fails when a tracked code file does not open with a comment about its job.

Tests are left out, as their names and test names say what they are about.
Stage new files, and run it from the project root.
"""

import os
import pathlib
import re
import subprocess
import sys

_SUFFIXES = ("js", "py", "sh", "ts", "tsx")
_TEST = re.compile(r"\.(test|spec)\.tsx?$|(^|/)test_[^/]*\.py$|_test\.py$")
# What opens a comment that speaks to a tool, which describes nothing.
_DIRECTIVE = (
    r"(?:/|@|eslint|shellcheck|prettier-ignore|globals? "
    r"|type:|pylint:|noqa|mypy:|ruff:)"
)
# A comment or docstring with words. A shebang may come before it.
_DESCRIPTION = re.compile(
    r"(?:#!.*\n)?\s*"
    r'(?:"""|//|/\*\*?|\#)'
    rf"(?![\s*]*{_DIRECTIVE})"
    r"[\s*]*[A-Za-z]"
)


def main() -> int:
    """Checks the working copy of every tracked code file but tests.

    Returns:
        Zero when each one says its job, and one otherwise.
    """
    listed = subprocess.run(
        ["git", "ls-files", "-z", "--", *(f":/*.{s}" for s in _SUFFIXES)],
        stdout=subprocess.PIPE,
        check=True,
    )
    status = 0
    for name in map(os.fsdecode, filter(None, listed.stdout.split(b"\0"))):
        if _TEST.search(name):
            continue
        if not _DESCRIPTION.match(pathlib.Path(name).read_text("utf-8")):
            print(
                f"{name}: say what the file is for in a comment at its top",
                file=sys.stderr,
            )
            status = 1
    return status


if __name__ == "__main__":
    sys.exit(main())
