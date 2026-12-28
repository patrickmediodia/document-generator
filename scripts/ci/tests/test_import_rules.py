"""Checks that the rules on which folder imports what refuse a wrong import."""

import pathlib
import shutil
import subprocess
import sys

import pytest

BACKEND = pathlib.Path(__file__).resolve().parents[3] / "backend"
SETTINGS = (
    "pyproject.toml",
    "word-imports.toml",
    "converter-imports.toml",
    "library-imports.toml",
    "processing-imports.toml",
    "database-imports.toml",
)
# The settings and the folder of each of Ruff's runs in check-static.sh.
EVERYTHING = ("pyproject.toml", ".")
WORD = ("word-imports.toml", "api/app/word")
CONVERTER = ("converter-imports.toml", "converter")
LIBRARY = ("library-imports.toml", "api/app/library")
PROCESSING = ("processing-imports.toml", "api/app/processing")
DATABASE = ("database-imports.toml", "api/app/library/database")


def _lint(
    project: pathlib.Path, run: tuple[str, str], file: str, code: str
) -> subprocess.CompletedProcess[str]:
    """Runs one of the check's Ruff runs on one planted file.

    Returns:
        The completed Ruff process with its findings.
    """
    for name in SETTINGS:
        shutil.copy(BACKEND / name, project / name)
    path = project / file
    path.parent.mkdir(parents=True)
    path.write_text(f'"""Planted."""\n\n{code}\n', encoding="utf-8")
    settings, folder = run
    command = [sys.executable, "-m", "ruff", "check", "--no-cache"]
    command += ["--config", settings, "--select", "TID251", folder]
    return subprocess.run(
        command, cwd=project, capture_output=True, text=True, check=False
    )


@pytest.mark.parametrize(
    ("run", "file", "code"),
    [
        (EVERYTHING, "api/app/library/planted.py", "import sqlite3"),
        (EVERYTHING, "api/app/library/planted.py", "import sqlalchemy"),
        (EVERYTHING, "api/app/backup/planted.py", "from sqlalchemy import orm"),
        (EVERYTHING, "api/app/web/planted.py", "import alembic"),
        (DATABASE, "api/app/library/database/planted.py", "import sqlite3"),
        (WORD, "api/app/word/planted.py", "import sqlalchemy"),
        (CONVERTER, "converter/converter_service/planted.py", "import alembic"),
        (EVERYTHING, "api/app/planted.py", "import converter_service"),
        (WORD, "api/app/word/planted.py", "from app.web import uploads"),
        (WORD, "api/app/word/planted.py", "from app.routers import pdfs"),
        (WORD, "api/app/word/planted.py", "from app.library import bin_days"),
        (WORD, "api/app/word/planted.py", "from app.backup import save"),
        (WORD, "api/app/word/planted.py", "from app.processing import hourly"),
        (WORD, "api/app/word/planted.py", "from app import main"),
        (WORD, "api/app/word/fields/planted.py", "from app import config"),
        (WORD, "api/app/word/planted.py", "import fastapi"),
        (WORD, "api/app/word/planted.py", "import starlette"),
        (WORD, "api/app/word/planted.py", "import sqlite3"),
        (WORD, "api/app/word/planted.py", "import converter_service"),
        (LIBRARY, "api/app/library/planted.py", "from app.web import guard"),
        (LIBRARY, "api/app/library/planted.py", "from app.processing import x"),
        (PROCESSING, "api/app/processing/planted.py", "from app.web import x"),
        (CONVERTER, "converter/tests/planted.py", "from app import errors"),
        (CONVERTER, "converter/converter_service/planted.py", "import app"),
        (CONVERTER, "converter/converter_service/planted.py", "import sqlite3"),
    ],
)
def test_refuses_a_wrong_import(
    tmp_path: pathlib.Path, run: tuple[str, str], file: str, code: str
) -> None:
    """Each banned import fails its run."""
    result = _lint(tmp_path, run, file, code)
    assert result.returncode != 0, result.stdout + result.stderr
    assert "TID251" in result.stdout, result.stdout + result.stderr


@pytest.mark.parametrize(
    ("run", "file", "code"),
    [
        (
            EVERYTHING,
            "api/app/library/database/planted.py",
            "import sqlalchemy",
        ),
        (
            EVERYTHING,
            "api/app/library/database/sqlite/planted.py",
            "import sqlite3",
        ),
        (
            DATABASE,
            "api/app/library/database/sqlite/planted.py",
            "import sqlite3",
        ),
        (DATABASE, "api/app/library/database/planted.py", "import sqlalchemy"),
        (
            EVERYTHING,
            "converter/converter_service/planted.py",
            "from converter_service import messages",
        ),
        (WORD, "api/app/word/planted.py", "from app import api_models"),
        (WORD, "api/app/word/planted.py", "from app import errors"),
        (CONVERTER, "converter/tests/planted.py", "import json"),
        (LIBRARY, "api/app/library/planted.py", "from app.word import results"),
        (
            PROCESSING,
            "api/app/processing/planted.py",
            "from app.library import template_library",
        ),
    ],
)
def test_accepts_a_right_import(
    tmp_path: pathlib.Path, run: tuple[str, str], file: str, code: str
) -> None:
    """What a folder may import passes its run."""
    result = _lint(tmp_path, run, file, code)
    assert result.returncode == 0, result.stdout + result.stderr
