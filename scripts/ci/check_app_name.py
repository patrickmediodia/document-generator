"""Fails when the app's name is written outside the one file that holds it.

The README's first line repeats it as its heading, because GitHub shows that as
it is, and must match. The old name may be written nowhere. The Compose names
and the GitHub address stay whatever the app is called. Stage new files, and run
it from the project root.
"""

import json
import os
import pathlib
import re
import subprocess
import sys

NAME_FILE = "frontend/src/app-name.json"
_README = "README.md"
# The words of a name, joined in any way.
_JOIN = r"[\s_-]*"
_OLD_NAME = r"documents?[\s_-]*generator"
_KEPT = re.compile(
    r"patrickmediodia/[\w.-]+"
    r"|documents-generator(?:_templates|-test|-speed)?(?![\w-])"
)


def _text(path: str) -> str:
    """Reads a tracked file.

    Returns:
        Its text, or nothing for a deleted file, a folder or a binary file.
    """
    file = pathlib.Path(path)
    content = file.read_bytes() if file.is_file() else b""
    return "" if b"\0" in content else content.decode(errors="replace")


def _check(path: str, name: str, written: re.Pattern[str]) -> bool:
    """Reports each place in a file where a name is written.

    Returns:
        True if the file is as it should be.
    """
    text = _KEPT.sub("", _text(path))
    clean = True
    if path == _README:
        heading, newline, rest = text.partition("\n")
        if heading != f"# {name}":
            print(
                f"{path}:1: make the heading '# {name}', the name in"
                f" {NAME_FILE}",
                file=sys.stderr,
            )
            clean = False
        text = newline + rest
    for found in written.finditer(text):
        line = text.count("\n", 0, found.start()) + 1
        print(
            f"{path}:{line}: write 'the app', or read the name from"
            f" {NAME_FILE}",
            file=sys.stderr,
        )
        clean = False
    return clean


def main() -> int:
    """Checks the working copy of every tracked file but the name's.

    Returns:
        Zero when only the README's heading repeats the name, and one otherwise.
    """
    named = json.loads(pathlib.Path(NAME_FILE).read_text("utf-8"))
    name = named["appName"].strip()
    if not name:
        print(f"{NAME_FILE}: give appName a name", file=sys.stderr)
        return 1
    words = _JOIN.join(map(re.escape, name.split()))
    written = re.compile(f"{words}|{_OLD_NAME}", re.IGNORECASE)
    listed = subprocess.run(
        ["git", "ls-files", "-z", "--", ":/", ":(exclude,top).workflow-kit"],
        stdout=subprocess.PIPE,
        check=True,
    )
    status = 0
    for path in map(os.fsdecode, filter(None, listed.stdout.split(b"\0"))):
        if path != NAME_FILE and not _check(path, name, written):
            status = 1
    return status


if __name__ == "__main__":
    sys.exit(main())
