"""Checks import diagnostics in isolated Python projects."""

import os
import pathlib
import subprocess
import sys


def _lint(
    project: pathlib.Path, source: str
) -> subprocess.CompletedProcess[str]:
    """Run Pylint with only the module import rule enabled.

    Returns:
        The completed Pylint process with captured diagnostics.
    """
    (project / "example.py").write_text(source, encoding="utf-8")
    plugins = pathlib.Path(__file__).resolve().parents[2]
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "pylint",
            f"--rcfile={os.devnull}",
            "--load-plugins=pylint_plugins",
            "--disable=all",
            "--enable=direct-symbol-import",
            "--score=no",
            "--persistent=no",
            "example.py",
        ],
        cwd=project,
        env={**os.environ, "PYTHONPATH": str(plugins)},
        capture_output=True,
        text=True,
        check=False,
    )


def test_rejects_direct_function_import(tmp_path: pathlib.Path) -> None:
    """A direct function import suggests the module-qualified call."""
    result = _lint(tmp_path, "from math import sqrt\nvalue = sqrt(4)\n")
    assert result.returncode == 16, result.stdout + result.stderr
    assert "example.py:1:0: C9001" in result.stdout
    assert "math.sqrt" in result.stdout


def test_allows_modules_and_typing_imports(tmp_path: pathlib.Path) -> None:
    """Module aliases, future features and typing symbols are allowed."""
    result = _lint(
        tmp_path,
        "from __future__ import annotations\n"
        "import math as maths\n"
        "from os import path as paths\n"
        "from collections.abc import Iterator\n"
        "from typing import Literal, TypedDict\n"
        "from typing_extensions import TypeIs\n",
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_skips_uncertain_imports(tmp_path: pathlib.Path) -> None:
    """Unresolved or conditional targets are left to review."""
    (tmp_path / "dynamic.py").write_text(
        "import os\n"
        "if os.getenv('CONFIG'):\n"
        "    from math import sqrt as chosen\n"
        "else:\n"
        "    import math as chosen\n",
        encoding="utf-8",
    )
    result = _lint(
        tmp_path,
        "from dynamic import chosen\n"
        "from missing_package import unknown\n"
        "from math import unknown\n",
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_checks_mixed_imports_without_executing(tmp_path: pathlib.Path) -> None:
    """Only the nonmodule names in an aliased import trigger diagnostics."""
    package = tmp_path / "sample"
    package.mkdir()
    (package / "__init__.py").write_text(
        "from pathlib import Path\n"
        "Path('executed').touch()\n"
        "from math import sqrt\n"
        "class Shape: pass\n"
        "SIZE = 2\n",
        encoding="utf-8",
    )
    (package / "tools.py").touch()
    result = _lint(
        tmp_path,
        "from sample import tools as lib, Shape as Form, sqrt, SIZE\n",
    )
    assert not (tmp_path / "executed").exists()
    assert result.returncode == 16, result.stdout + result.stderr
    assert result.stdout.count("C9001") == 3
    for name in ("Shape", "sqrt", "SIZE"):
        assert f"sample.{name}" in result.stdout
