"""Uploads to an application and looks into its database."""

import contextlib
import pathlib
import sqlite3

import apps
import documents
from fastapi import testclient
import httpx2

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
