"""Checks that Pylint finds the modules that tests import by bare name."""

import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
BACKEND = ROOT / "backend"


def _modules() -> set[str]:
    """Names every module beside the tests that a test can import.

    Returns:
        The names by which tests import them.
    """
    return {
        path.stem
        for top in ("api/tests", "converter/tests")
        for path in (BACKEND / top).rglob("*.py")
        if not path.name.startswith("test_") and path.name != "conftest.py"
    }


def _search_path() -> str:
    """Works out the PYTHONPATH that check-static.sh gives Pylint.

    Returns:
        The value, from the script's own lines.
    """
    script = (ROOT / "scripts/check-static.sh").read_text(encoding="utf-8")
    lines = re.findall(
        r'^(test_folders="\$\(.*?\)")$|^PYTHONPATH=("[^"]*")',
        script,
        re.MULTILINE | re.DOTALL,
    )
    (setup, _), (_, value) = lines
    return subprocess.run(
        ["sh", "-eu", "-c", f"{setup}\nprintf %s {value}"],
        cwd=BACKEND,
        capture_output=True,
        text=True,
        check=True,
    ).stdout


def test_refuses_a_direct_import_of_every_module(
    tmp_path: pathlib.Path,
) -> None:
    """An import that Pylint cannot resolve would pass without a word."""
    modules = _modules()
    planted = tmp_path / "planted.py"
    planted.write_text(
        '"""Planted."""\n\n'
        + "".join(f"from {name} import __doc__\n" for name in modules),
        encoding="utf-8",
    )
    command = [sys.executable, "-m", "pylint", "--rcfile=pylintrc"]
    command += ["--load-plugins=pylint_plugins", str(planted)]

    output = subprocess.run(
        command,
        cwd=BACKEND,
        env={**os.environ, "PYTHONPATH": _search_path()},
        capture_output=True,
        text=True,
        check=False,
    ).stdout

    refused = set(re.findall(r"C9001: Import (\w+) and", output))
    assert modules
    assert refused == modules, output
