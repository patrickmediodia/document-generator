"""Print the coverage totals of both reports as a Markdown table.

    python3 scripts/ci/summarize_coverage.py coverage

Any percentage is valid. Require totals and both HTML indexes.
"""

import json
import pathlib
import sys

_NOTE = (
    "Code that only a child process runs is not counted, such as the backend's "
    "checking and filling of a document in its own process. The downloadable "
    "`coverage` reports list each file and the lines no test ran."
)


class _InvalidReportError(Exception):
    """Describe a validation failure without including report data."""


def _share(covered: int, total: int) -> str:
    if not 0 <= covered <= total:
        raise _InvalidReportError(
            "covered count must be between zero and total"
        )
    if total == 0:
        return "none"
    return f"{100 * covered / total:.1f}% ({covered} of {total})"


def _number(report: object, *keys: str) -> int:
    missing = "the report has no " + ".".join(keys)
    for key in keys:
        if not isinstance(report, dict):
            raise _InvalidReportError(missing)
        report = report.get(key)
    if not isinstance(report, int) or isinstance(report, bool):
        raise _InvalidReportError(missing)
    return report


def _lines(covered: int, total: int) -> str:
    if total == 0:
        raise _InvalidReportError(
            "a report has no lines, so nothing was measured"
        )
    return _share(covered, total)


def _backend_row(path: pathlib.Path) -> str:
    report: object = json.loads(path.read_text(encoding="utf-8"))
    lines = _lines(
        _number(report, "totals", "covered_lines"),
        _number(report, "totals", "num_statements"),
    )
    branches = _share(
        _number(report, "totals", "covered_branches"),
        _number(report, "totals", "num_branches"),
    )
    return f"| Backend | {lines} | {branches} |"


def _page_row(path: pathlib.Path) -> str:
    report: object = json.loads(path.read_text(encoding="utf-8"))
    lines, branches = (
        share(
            _number(report, "total", kind, "covered"),
            _number(report, "total", kind, "total"),
        )
        for share, kind in ((_lines, "lines"), (_share, "branches"))
    )
    return f"| Page | {lines} | {branches} |"


def _validate_indexes(folder: pathlib.Path) -> None:
    for name in ("page/index.html", "backend/html/index.html"):
        index = folder / name
        if not index.is_file() or not index.stat().st_size:
            raise _InvalidReportError(f"missing or empty {name}")


_READ_ERRORS = (OSError, ValueError, RecursionError)


def main() -> int:
    """Summarize the reports under the folder named on the command line.

    Returns:
        Zero when both reports were read, one otherwise.
    """
    folder = pathlib.Path(sys.argv[1])
    try:
        rows = [
            _backend_row(folder / "backend" / "totals.json"),
            _page_row(folder / "page" / "coverage-summary.json"),
        ]
        _validate_indexes(folder)
    except _READ_ERRORS:
        print(
            "Check both coverage reports for readable JSON and HTML.",
            file=sys.stderr,
        )
        return 1
    except _InvalidReportError as error:
        print(f"Cannot summarize the coverage: {error}", file=sys.stderr)
        return 1
    print("## Coverage", "", "| Part | Lines | Branches |", sep="\n")
    print("| --- | --- | --- |", *rows, "", _NOTE, sep="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
