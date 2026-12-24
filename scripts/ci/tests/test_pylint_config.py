"""Checks that Pylint rejects misconfiguration in the project settings."""

import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[3]
PYLINTRC = ROOT / "backend/pylintrc"


def _lint(
    project: pathlib.Path, settings: str
) -> subprocess.CompletedProcess[str]:
    """Run Pylint on a valid module with the supplied settings.

    Returns:
        The completed Pylint process with captured diagnostics.
    """
    (project / "pylintrc").write_text(settings, encoding="utf-8")
    # Pylint scores only modules with statements, and a passing score could hide
    # a configuration error.
    (project / "example.py").write_text(
        '"""Example."""\n\nVALUE = 1\n', encoding="utf-8"
    )
    return subprocess.run(
        [sys.executable, "-m", "pylint", "--rcfile=pylintrc", "example.py"],
        cwd=project,
        capture_output=True,
        text=True,
        check=False,
    )


def test_accepts_project_settings(tmp_path: pathlib.Path) -> None:
    """The committed settings contain no configuration diagnostics."""
    result = _lint(tmp_path, PYLINTRC.read_text(encoding="utf-8"))
    assert result.returncode == 0, result.stdout + result.stderr
    assert not result.stdout


@pytest.mark.parametrize(
    ("original", "replacement", "message"),
    [
        ("load-plugins=", "load-plugins=missing_plugin", "bad-plugin-value"),
        ("disable=R,", "disable=R, missing-rule,", "unknown-option-value"),
        ("[MAIN]", "[MAIN]\nmissing-option=yes", "unrecognized-option"),
    ],
)
def test_rejects_misconfiguration(
    tmp_path: pathlib.Path, original: str, replacement: str, message: str
) -> None:
    """Invalid settings are reported and fail an otherwise clean run."""
    settings = PYLINTRC.read_text(encoding="utf-8")
    assert settings.count(f"\n{original}\n") == 1
    result = _lint(
        tmp_path,
        settings.replace(f"\n{original}\n", f"\n{replacement}\n"),
    )
    assert message in result.stdout, result.stdout + result.stderr
    assert result.returncode != 0, result.stdout + result.stderr
