"""Checks the backend's import rules on copies with planted imports."""

import itertools
import os
import pathlib
import shutil
import subprocess
import sys
import tomllib

import grimp
import pytest

BACKEND = pathlib.Path(__file__).resolve().parents[3] / "backend"
WORD = "api/app/word"
LIBRARY = "api/app/library"
DATABASE = "api/app/library/database"
PROCESSING = "api/app/processing"
SERVICE = "converter/converter_service"
TESTS = "converter/tests"

FORBIDDEN = [
    ("api/app", "import converter_service"),
    (DATABASE, "import sqlite3"),
    (DATABASE, "import converter_service"),
    (WORD, "from app.web import uploads"),
    (WORD, "from app.routers import pdfs"),
    (WORD, "from app.library import bin_days"),
    (WORD, "from app.backup import save"),
    (WORD, "from app.processing import hourly"),
    (WORD, "from app import main"),
    (f"{WORD}/fields", "from app import config"),
    (WORD, "import fastapi"),
    (WORD, "import starlette"),
    (WORD, "import sqlite3"),
    (WORD, "import sqlalchemy"),
    (WORD, "import alembic"),
    (WORD, "import converter_service"),
    (LIBRARY, "from app.web import guard"),
    (LIBRARY, "from app.processing import hourly"),
    (LIBRARY, "import app.main"),
    (LIBRARY, "import app.routers"),
    (PROCESSING, "import app.web"),
    (PROCESSING, "import app.main"),
    (PROCESSING, "import app.routers"),
    (SERVICE, "import app"),
    (SERVICE, "import sqlite3"),
    (SERVICE, "import sqlalchemy"),
    (SERVICE, "import alembic"),
    (TESTS, "from app import errors"),
    (TESTS, "import sqlalchemy"),
    (TESTS, "import sqlite3"),
    (TESTS, "import alembic"),
    (f"{TESTS}/inside", "import app.word"),
]


def _lint(project: pathlib.Path) -> subprocess.CompletedProcess[str]:
    """Runs the import contracts in a copy of the backend.

    Returns:
        The process with its findings.
    """
    command = pathlib.Path(sys.executable).with_name("lint-imports")
    return subprocess.run(
        [command, "--no-logo", "--no-cache", "pyproject.toml"],
        cwd=project,
        env={**os.environ, "PYTHONPATH": "api:converter"},
        capture_output=True,
        text=True,
        check=False,
    )


def test_import_contracts(tmp_path: pathlib.Path) -> None:
    """Comments that silence other tools cannot hide a forbidden import."""
    shutil.copy(BACKEND / "pyproject.toml", tmp_path)
    for folder in ("api/app", "converter"):
        shutil.copytree(
            BACKEND / folder,
            tmp_path / folder,
            ignore=shutil.ignore_patterns("__pycache__"),
        )
    nested = tmp_path / DATABASE / "sqlite/nested"
    nested.mkdir(exist_ok=True)
    (nested / "__init__.py").touch()
    for filename, code in [
        (f"{DATABASE}/__init__.py", "import sqlalchemy"),
        (f"{DATABASE}/sqlite/__init__.py", "import sqlite3"),
        (f"{DATABASE}/sqlite/nested/valid.py", "import sqlite3"),
        (f"{TESTS}/test_drawn.py", "import app"),
        (f"{TESTS}/test_links.py", "import app"),
        (f"{DATABASE}/valid.py", "import sqlalchemy"),
        (f"{DATABASE}/sqlite/valid.py", "import sqlite3"),
        (f"{SERVICE}/valid.py", "from converter_service import messages"),
        (f"{WORD}/valid.py", "from app import api_models, errors"),
        (f"{TESTS}/valid.py", "import json"),
        (f"{LIBRARY}/valid.py", "from app.word import results"),
        (f"{PROCESSING}/valid.py", "from app.library import template_library"),
    ]:
        with (tmp_path / filename).open("a", encoding="utf-8") as stream:
            stream.write(f"\n{code}\n")
    clean = _lint(tmp_path)
    assert clean.returncode == 0, clean.stdout + clean.stderr

    for cycle in ("ab", "xyz"):
        for source, target in itertools.pairwise(cycle + cycle[0]):
            sibling = tmp_path / WORD / source
            sibling.mkdir()
            (sibling / "__init__.py").touch()
            (sibling / "planted.py").write_text(
                f"import app.word.{target}  # noqa\n", encoding="utf-8"
            )
        result = _lint(tmp_path)
        assert result.returncode == 1, result.stdout + result.stderr
        assert "No cycles are allowed in app.word" in result.stdout
        for source in cycle:
            shutil.rmtree(tmp_path / WORD / source)

    for number, (folder, code) in enumerate(FORBIDDEN):
        module = tmp_path / folder / f"planted_{number}.py"
        module.write_text(
            f"# ruff: noqa\n{code}  # noqa: TID251\n", encoding="utf-8"
        )
    result = _lint(tmp_path)
    assert result.returncode == 1, result.stdout + result.stderr
    for number, fault in enumerate(FORBIDDEN):
        assert f"planted_{number} ->" in result.stdout, (fault, result.stdout)


def test_import_coverage(monkeypatch: pytest.MonkeyPatch) -> None:
    """Grimp must see every Python file under api/app and converter."""
    roots = {
        "app": BACKEND / "api",
        "converter_service": BACKEND / "converter",
        "converter": BACKEND,
    }
    for root in roots.values():
        monkeypatch.syspath_prepend(root)
    for folder in ("api/app", SERVICE):
        marker = BACKEND / folder / "__init__.py"
        assert marker.is_file(), f"Restore {marker} to keep a regular package"

    with (BACKEND / "pyproject.toml").open("rb") as config:
        packages = tomllib.load(config)["tool"]["importlinter"]["root_packages"]
    graph = grimp.build_graph(*packages, cache_dir=None)
    checked = set()
    for module in graph.modules:
        parts = module.split(".")
        path = roots[parts[0]].joinpath(*parts)
        checked.add(
            path / "__init__.py" if path.is_dir() else path.with_suffix(".py")
        )

    for filename in (
        f"{TESTS}/test_drawn.py",
        f"{TESTS}/test_links.py",
        f"{DATABASE}/__init__.py",
        f"{DATABASE}/sqlite/__init__.py",
    ):
        assert BACKEND / filename in checked, (
            f"Restore {filename} or update its import exception."
        )

    for folder in ("api/app", "converter"):
        for path in (BACKEND / folder).rglob("*"):
            if path.suffix in {".py", ".pyi", ".ipynb"}:
                assert path in checked, (
                    f"Import Linter skips {path}. Use a name like example.py "
                    "in a checked package and add missing __init__.py files."
                )


@pytest.mark.parametrize(
    ("folder", "code", "expected"),
    [
        (LIBRARY, "import sqlite3", 1),
        (LIBRARY, "import sqlalchemy", 1),
        ("api/app/backup", "from sqlalchemy import orm", 1),
        ("api/app/web", "import alembic", 1),
        ("api/app", "import converter_service", 1),
        (TESTS, "import sqlalchemy", 1),
        (DATABASE, "import sqlalchemy", 0),
        (f"{DATABASE}/sqlite", "import sqlite3", 0),
        (SERVICE, "from converter_service import messages", 0),
    ],
)
def test_ruff_import_bans(
    tmp_path: pathlib.Path, folder: str, code: str, expected: int
) -> None:
    """The general Ruff check also covers tests and scripts."""
    shutil.copy(BACKEND / "pyproject.toml", tmp_path)
    path = tmp_path / folder / "planted.py"
    path.parent.mkdir(parents=True)
    path.write_text(code, encoding="utf-8")
    command = [sys.executable, "-m", "ruff", "check", "--ignore-noqa"]
    result = subprocess.run(
        [*command, "--config", "pyproject.toml", "--select", "TID251", "."],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == expected, result.stdout + result.stderr
    if expected:
        assert "TID251" in result.stdout, result.stdout + result.stderr
