"""Reject noqa directives in every Git-tracked .py and .pyi file.

Copy this script from the approved Workflow Kit revision to
scripts/ci/check_noqa.py in your project. Preserve any local changes.
Stage new files and run the check from the project root with Python 3.14.

    python3 scripts/ci/check_noqa.py

Remove all reported directives and fix the underlying lint violations
without substitute ignores or exclusions. Rerun the check and your linter.
Require the same check locally and in blocking CI. Any directive or
incomplete scan fails the check.

To roll back, restore the previous script and CI configuration together,
preserving unrelated edits.
"""

import os
import pathlib
import re
import subprocess
import sys
import tokenize

# A directive can follow another comment on the same line.
_DIRECTIVE = re.compile(r"#\s*(?:(?:ruff|flake8)\s*:\s*)?noqa\b", re.IGNORECASE)


def _check(path: str) -> bool:
    """Report all directives found while reading one source file.

    Returns:
        True if the file was fully scanned and contains no directives.
    """
    if not pathlib.Path(path).is_file():
        print(f"{path}: cannot scan missing or non-file path", file=sys.stderr)
        return False
    clean = True
    try:
        with tokenize.open(path) as source:
            for token in tokenize.generate_tokens(source.readline):
                if token.type != tokenize.COMMENT:
                    continue
                for _ in _DIRECTIVE.finditer(token.string):
                    print(
                        f"{path}:{token.start[0]}: remove the noqa directive "
                        "and fix the lint violation",
                        file=sys.stderr,
                    )
                    clean = False
    except (
        OSError,
        SyntaxError,
        UnicodeError,
        LookupError,
        tokenize.TokenError,
    ) as error:
        print(f"{path}: cannot scan Python source: {error}", file=sys.stderr)
        return False
    return clean


def main() -> int:
    """Check the working copy of every tracked Python source and stub.

    Returns:
        Zero for a clean scan, one for violations or an incomplete scan.
    """
    try:
        tracked = subprocess.run(
            ["git", "ls-files", "-z", "--", ":/*.py", ":/*.pyi"],
            stdout=subprocess.PIPE,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError) as error:
        print(f"Cannot list tracked Python files: {error}", file=sys.stderr)
        return 1

    status = 0
    for name in tracked.stdout.split(b"\0"):
        if name and not _check(os.fsdecode(name)):
            status = 1
    return status


if __name__ == "__main__":
    sys.exit(main())
