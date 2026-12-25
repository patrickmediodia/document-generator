"""Uploads to an application and looks into its database."""

import contextlib
import datetime
import hashlib
import pathlib
import sqlite3
import subprocess
import sys
import uuid

import apps
import documents
from fastapi import testclient
import httpx2

from app import api_models
from app.database import sqlite

LETTER = documents.docx(documents.paragraph("{{a}}"))
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def client(directory: pathlib.Path) -> testclient.TestClient:
    """Builds a client of an application, which starts when it is entered.

    Returns:
        The client.
    """
    return testclient.TestClient(
        apps.create(directory), base_url="http://localhost"
    )


def upload(
    of: testclient.TestClient,
    content: bytes = LETTER,
    filename: str = "a.docx",
) -> httpx2.Response:
    """Uploads a file.

    Returns:
        The response.
    """
    return of.post(
        "/api/templates",
        params={"filename": filename},
        content=content,
        headers={"content-type": DOCX},
    )


def query(directory: pathlib.Path, sql: str) -> list[tuple[object, ...]]:
    """Runs one statement on the database, beside the application.

    Returns:
        The rows.
    """
    path = directory / "templates.sqlite3"
    with contextlib.closing(sqlite3.connect(path, autocommit=True)) as database:
        return database.execute(sql).fetchall()


def unmatched(directory: pathlib.Path) -> list[tuple[object, ...]]:
    """Finds templates without a hash, and hashes without a template.

    Returns:
        The IDs that are in one table only.
    """
    return query(
        directory,
        "SELECT id FROM templates WHERE id NOT IN"
        " (SELECT template_id FROM template_hashes)"
        " UNION ALL SELECT template_id FROM template_hashes"
        " WHERE template_id NOT IN (SELECT id FROM templates)",
    )


def template(
    content: bytes,
    name: str = "Template",
    uploaded_at: datetime.datetime | None = None,
) -> api_models.Template:
    """Describes a file as a template without fields or notices.

    Returns:
        The template, with a new ID, uploaded now unless a time is given.
    """
    return api_models.Template(
        id=uuid.uuid4(),
        name=name,
        uploaded_at=uploaded_at or datetime.datetime.now(datetime.UTC),
        sha256=hashlib.sha256(content).hexdigest(),
        fields=[],
        notices=[],
    )


def add_large_templates(directory: pathlib.Path) -> None:
    """Creates a library with five templates whose files are 5 MB each."""
    store = sqlite.Database(directory)
    store.prepare()
    for number in range(5):
        content = bytes([number]) * 5 * 1024 * 1024
        store.add(template(content, "Large"), content)


# Its own process, because the app's tests make theirs unreadable.
_COUNT_READS = """
import pathlib, sys
from app.database import sqlite

def bytes_read():
    return int(pathlib.Path("/proc/self/io").read_text().split()[1])

store = sqlite.Database(pathlib.Path(sys.argv[1]))
before = bytes_read()
getattr(store, sys.argv[2])()
print(bytes_read() - before)
"""


def bytes_read_by(directory: pathlib.Path, method: str) -> int:
    """Counts what a method of the store reads. Only Linux can count it.

    Returns:
        The number of bytes.
    """
    counted = subprocess.run(
        [sys.executable, "-c", _COUNT_READS, str(directory), method],
        cwd=pathlib.Path(__file__).resolve().parents[1],
        check=True,
        capture_output=True,
        text=True,
    )
    return int(counted.stdout)
