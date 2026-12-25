"""Exercise the summary of the coverage reports."""

import json
import pathlib
import subprocess
import sys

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


def test_totals_of_both_reports(tmp_path: pathlib.Path) -> None:
    """Both parts show their lines and branches, and what is not counted."""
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

    result = _run(tmp_path)

    assert result.returncode == 0, result.stderr
    assert "| Backend | 75.0% (90 of 120) | 33.3% (1 of 3) |" in result.stdout
    assert "| Page | 62.5% (5 of 8) | none |" in result.stdout
    assert "child process runs is not counted" in result.stdout


def test_missing_report_fails(tmp_path: pathlib.Path) -> None:
    """A report that was not made is an error, not an empty summary."""
    assert _run(tmp_path).returncode != 0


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
