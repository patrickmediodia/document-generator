"""Checks that `noqa` and like comments hide no fault from `ruff check`."""

import json
import pathlib
import re
import shlex
import shutil
import string
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[3]
OPTION = "--ignore-noqa"
# How check-static.sh starts each run.
START = ["uv", "run", "--locked", "ruff", "check"]
# For each of the script's runs, by its settings and selected rules: a folder
# that it lints, a rule that it applies, and the lines before, at and after a
# fault of that rule.
FAULTS = {
    ("pyproject.toml", ""): ("api/app", "F401", "", "import os", ""),
    ("word-imports.toml", "TID251"): (
        "api/app/word",
        "TID251",
        "",
        "import fastapi",
        "",
    ),
    ("converter-imports.toml", "TID251"): (
        "converter/converter_service",
        "TID251",
        "",
        "import app",
        "",
    ),
    ("library-imports.toml", "TID251"): (
        "api/app/library",
        "TID251",
        "",
        "import app.web",
        "",
    ),
    ("processing-imports.toml", "TID251"): (
        "api/app/processing",
        "TID251",
        "",
        "import app.web",
        "",
    ),
    ("database-imports.toml", "TID251"): (
        "api/app/library/database",
        "TID251",
        "",
        "import sqlite3",
        "",
    ),
    ("pyproject.toml", "PLR1702,DOC201,DOC501"): (
        "api/app",
        "DOC201",
        "def give() -> int:\n",
        '    """Gives."""',
        "\n    return 1",
    ),
}


def _calls() -> list[list[str]]:
    """Reads every `ruff check` call of check-static.sh.

    Returns:
        The words of each call, with the script's variables filled in.
    """
    script = (ROOT / "scripts/check-static.sh").read_text(encoding="utf-8")
    variables = dict(re.findall(r"^(\w+)=([\w./-]+)$", script, re.MULTILINE))
    calls = []
    for line in script.replace("\\\n", " ").splitlines():
        words = shlex.split(line, comments=True)
        if "ruff" in words and "check" in words:
            calls.append(
                [string.Template(word).substitute(variables) for word in words]
            )
    return calls


def _run_of(call: list[str]) -> tuple[str, str]:
    """Tells the script's runs apart.

    Returns:
        The settings file of a call and the rules that it selects.
    """
    selected = call[call.index("--select") + 1] if "--select" in call else ""
    return call[call.index("--config") + 1], selected


def _commented(rule: str, before: str, line: str, after: str) -> list[str]:
    """Writes a fault once for each comment that can turn its rule off.

    Returns:
        The source of one module for each kind.
    """
    code = f"{before}{line}{after}"
    indent = line[: len(line) - len(line.lstrip())]
    at_the_line = [
        f"{line}  # noqa: {rule}",
        f"{line}  # noqa",
        f"{line}  # NOQA:{rule}",
        f"{line}  # ruff: ignore[{rule}]",
        f"{indent}# ruff: ignore[{rule}]\n{line}",
    ]
    around_the_code = [
        f"# ruff: noqa: {rule}\n{code}",
        f"# ruff: noqa\n{code}",
        f"# flake8: noqa\n{code}",
        f"# flake8: noqa: {rule}\n{code}",
        f"# ruff: file-ignore[{rule}]\n{code}",
        f"# ruff: disable[{rule}]\n{code}",
        f"# ruff: disable[{rule}]\n{code}\n# ruff: enable[{rule}]",
    ]
    modules = [f"{before}{changed}{after}" for changed in at_the_line]
    return [
        f'"""Planted."""\n\n{module}\n' for module in modules + around_the_code
    ]


def _reported(
    project: pathlib.Path, options: list[str], rule: str
) -> set[pathlib.Path]:
    """Runs Ruff as a call of the script does, on a planted project.

    Returns:
        The files in which Ruff reports the rule.
    """
    command = [sys.executable, "-m", "ruff", "check", *options]
    command += ["--no-cache", "--output-format=json"]
    result = subprocess.run(
        command,
        cwd=project / "backend",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode in {0, 1}, result.stderr
    findings: object = json.loads(result.stdout)
    assert isinstance(findings, list), result.stdout
    reported = set()
    for finding in findings:
        assert isinstance(finding, dict), result.stdout
        filename = finding.get("filename")
        assert isinstance(filename, str), result.stdout
        if finding.get("code") == rule:
            reported.add(pathlib.Path(filename))
    return reported


def test_every_ruff_check_ignores_noqa_comments() -> None:
    """Each call has the option, and a fault planted for it below."""
    calls = _calls()

    for call in calls:
        assert call[: len(START)] == START, f"start the call with {START}"
        assert OPTION in call, f"add {OPTION} to {shlex.join(call)}"
    assert sorted(map(_run_of, calls)) == sorted(FAULTS), (
        "give each `ruff check` run of check-static.sh one entry in FAULTS"
    )


@pytest.mark.parametrize("run", FAULTS)
def test_no_rule_comment_hides_a_fault(
    tmp_path: pathlib.Path, run: tuple[str, str]
) -> None:
    """Each planted comment hides the fault, but not from the script's run."""
    (call,) = [call for call in _calls() if _run_of(call) == run]
    folder, rule, before, line, after = FAULTS[run]
    for name in ("backend", "scripts/pylint_plugins", "scripts/ci"):
        (tmp_path / name).mkdir(parents=True)
    for name in ("tests/container", "tests/speed", f"backend/{folder}"):
        (tmp_path / name).mkdir(parents=True)
    for settings in (ROOT / "backend").glob("*.toml"):
        shutil.copy(settings, tmp_path / "backend")
    planted = set()
    for number, module in enumerate(_commented(rule, before, line, after)):
        path = tmp_path / "backend" / folder / f"planted_{number}.py"
        path.write_text(module, encoding="utf-8")
        planted.add(path)
    options = call[len(START) :]

    without = [word for word in options if word != OPTION]
    shown = planted & _reported(tmp_path, without, rule)
    assert not shown, "these comments hide nothing, so they prove nothing"
    hidden = planted - _reported(tmp_path, options, rule)
    assert not hidden, "\n".join(path.read_text("utf-8") for path in hidden)
