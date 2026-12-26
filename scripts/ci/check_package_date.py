"""Fail when the converter's update date is over 35 days old.

Changing that date makes the next build install the newest packages.

    python3 scripts/ci/check_package_date.py backend/converter/Dockerfile
"""

import datetime
import pathlib
import re
import sys

LIMIT_DAYS = 35
_DATE_LINE = re.compile(
    r"^ENV PACKAGES_UPDATED=(\d{4}-\d{2}-\d{2})$", re.MULTILINE
)


def main() -> int:
    """Check the file named on the command line, today or on a given date.

    Returns:
        Zero for a recent date, one for an old, future or missing one.
    """
    path = pathlib.Path(sys.argv[1])
    today = (
        datetime.date.fromisoformat(sys.argv[2])
        if len(sys.argv) > 2
        else datetime.datetime.now(datetime.UTC).date()
    )
    found = _DATE_LINE.search(path.read_text(encoding="utf-8"))
    if found is None:
        print(f"{path} has no date in PACKAGES_UPDATED", file=sys.stderr)
        return 1
    age = (today - datetime.date.fromisoformat(found[1])).days
    if age < 0:
        print(f"{path}: {found[1]} is in the future", file=sys.stderr)
        return 1
    report = f"{path}: the packages' date is {age} days old."
    if age > LIMIT_DAYS:
        print(
            f"{report} The limit is {LIMIT_DAYS}: change it to today.",
            file=sys.stderr,
        )
        return 1
    print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
