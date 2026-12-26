"""Checks that Pylint finds the helper modules that tests import."""

import ast
import os
import pathlib
import re
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[3]
BACKEND = ROOT / "backend"
# Every folder here holds modules that tests import by their bare name.
HELPERS = ("api/tests/helpers", "converter/tests")


def _folders() -> list[str]:
    found = [
        path
        for top in HELPERS
        for path in (BACKEND / top, *(BACKEND / top).rglob("*"))
        if path.is_dir() and any(path.glob("*.py"))
    ]
    return sorted(path.relative_to(BACKEND).as_posix() for path in found)


def _symbol(folder: str) -> tuple[str, str]:
    """Picks a module of a folder, and a function or class that it defines.

    Returns:
        The module's name and the symbol's name.

    Raises:
        AssertionError: The folder has no module with a function or class.
    """
    for path in sorted((BACKEND / folder).glob("*.py")):
        if path.name.startswith("test_"):
            continue
        for node in ast.parse(path.read_bytes()).body:
            if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                return path.stem, node.name
    raise AssertionError(f"{folder} has no module to plant an import of")


def _search_path() -> str:
    """Works out the PYTHONPATH that check-static.sh gives Pylint.

    Returns:
        The value, from the script's own lines.
    """
    script = (ROOT / "scripts/check-static.sh").read_text(encoding="utf-8")
    flags = re.MULTILINE | re.DOTALL
    setup = re.findall(r'^helpers="\$\(.*?\)"$', script, flags)
    value = re.findall(r'^PYTHONPATH=("[^"]*")', script, re.MULTILINE)
    assert len(value) == 1
    program = "\n".join([*setup, f"printf %s {value[0]}"])
    return subprocess.run(
        ["sh", "-eu", "-c", program],
        cwd=BACKEND,
        capture_output=True,
        text=True,
        check=True,
    ).stdout


@pytest.mark.parametrize("folder", _folders())
def test_refuses_a_direct_import_of_a_helper(
    tmp_path: pathlib.Path, folder: str
) -> None:
    """A helper that Pylint cannot find would pass without a word."""
    module, symbol = _symbol(folder)
    planted = tmp_path / "planted.py"
    planted.write_text(
        f'"""Planted."""\n\nfrom {module} import {symbol}\n\n'
        f"VALUE = {symbol}\n",
        encoding="utf-8",
    )
    command = [sys.executable, "-m", "pylint", "--rcfile=pylintrc"]
    command += ["--load-plugins=pylint_plugins", str(planted)]

    result = subprocess.run(
        command,
        cwd=BACKEND,
        env={**os.environ, "PYTHONPATH": _search_path()},
        capture_output=True,
        text=True,
        check=False,
    )

    output = result.stdout + result.stderr
    assert "direct-symbol-import" in result.stdout, output
