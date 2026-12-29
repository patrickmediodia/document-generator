"""Exercise the summary of the coverage reports."""

import json
import pathlib
import subprocess
import sys

import pytest

SUMMARY = pathlib.Path(__file__).resolve().parents[1] / "summarize_coverage.py"


def _write(path: pathlib.Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


def _run(folder: pathlib.Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SUMMARY), str(folder)],
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.fixture(name="reports")
def _reports(tmp_path: pathlib.Path) -> pathlib.Path:
    """Make a pair of reports.

    Returns:
        The coverage folder.
    """
    _write(
        tmp_path / "backend" / "totals.json",
        {
            "totals": {
                "covered_lines": 90,
                "num_statements": 120,
                "covered_branches": 1,
                "num_branches": 3,
            }
        },
    )
    _write(
        tmp_path / "page" / "coverage-summary.json",
        {
            "total": {
                "lines": {"covered": 5, "total": 8},
                "branches": {"covered": 0, "total": 0},
            }
        },
    )

    for index in ("page/index.html", "backend/html/index.html"):
        path = tmp_path / index
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("<html>Report</html>", encoding="utf-8")
    return tmp_path


def test_totals_of_both_reports(reports: pathlib.Path) -> None:
    """Both parts show their lines and branches, and what is not counted."""
    result = _run(reports)

    assert result.returncode == 0, result.stderr
    assert "| Backend | 75.0% (90 of 120) | 33.3% (1 of 3) |" in result.stdout
    assert "| Page | 62.5% (5 of 8) | none |" in result.stdout
    assert "child process runs is not counted" in result.stdout


def test_missing_report_fails(tmp_path: pathlib.Path) -> None:
    """A report that was not made is an error, not an empty summary."""
    result = _run(tmp_path)
    assert result.returncode != 0
    assert str(tmp_path) not in result.stderr


def test_report_without_lines_fails(tmp_path: pathlib.Path) -> None:
    """A part with no lines was not measured."""
    _write(
        tmp_path / "backend" / "totals.json",
        {
            "totals": {
                "covered_lines": 0,
                "num_statements": 0,
                "covered_branches": 0,
                "num_branches": 0,
            }
        },
    )
    nothing = {"covered": 0, "total": 0}
    _write(
        tmp_path / "page" / "coverage-summary.json",
        {"total": {"lines": nothing, "branches": nothing}},
    )

    result = _run(tmp_path)

    assert result.returncode != 0
    assert "no lines" in result.stderr


@pytest.mark.parametrize(
    ("part", "field", "value"),
    [
        ("backend", "num_statements", True),
        ("backend", "covered_lines", 121),
        ("backend", "num_branches", -1),
        ("page", "covered", 9),
        ("page", "covered", -1),
        ("page", "total", 2.5),
        pytest.param("page", "total", "::error::private", id="command"),
    ],
)
def test_invalid_counts(
    reports: pathlib.Path, part: str, field: str, value: object
) -> None:
    """Reject impossible counts without printing report data."""
    if part == "backend":
        path = reports / part / "totals.json"
        report = json.loads(path.read_text(encoding="utf-8"))
        report["totals"][field] = value
    else:
        path = reports / part / "coverage-summary.json"
        report = json.loads(path.read_text(encoding="utf-8"))
        report["total"]["lines"][field] = value
    _write(path, report)
    result = _run(reports)
    assert result.returncode != 0
    assert not result.stdout
    assert "private" not in result.stderr


@pytest.mark.parametrize("name", ["page/index.html", "backend/html/index.html"])
@pytest.mark.parametrize("empty", [True, False])
def test_missing_html(reports: pathlib.Path, name: str, *, empty: bool) -> None:
    """Both trees need a nonempty index before printing the summary."""
    index = reports / name
    if empty:
        index.write_bytes(b"")
    else:
        index.unlink()
    result = _run(reports)
    assert result.returncode != 0
    assert not result.stdout
    assert str(reports) not in result.stderr
