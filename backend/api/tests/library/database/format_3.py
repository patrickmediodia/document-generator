"""Writes a library as the app that uses format 3 leaves it."""

import contextlib
import json
import pathlib
import typing
import uuid

import stores

# Written out here, so that a change to what the app takes for format 3 shows.
_CREATE = (
    """
CREATE TABLE IF NOT EXISTS files (
  sha256 TEXT PRIMARY KEY
    CHECK (length(sha256) = 64 AND sha256 NOT GLOB '*[^0-9a-f]*'),
  size INTEGER NOT NULL
) STRICT, WITHOUT ROWID
""",
    """
CREATE TABLE IF NOT EXISTS templates (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  uploaded_at TEXT NOT NULL,
  fields TEXT NOT NULL,
  notices TEXT NOT NULL,
  sha256 TEXT NOT NULL REFERENCES files (sha256)
) STRICT
""",
    "CREATE UNIQUE INDEX IF NOT EXISTS templates_sha256 ON templates (sha256)",
    (
        "CREATE INDEX IF NOT EXISTS templates_uploaded_at"
        " ON templates (uploaded_at)"
    ),
)


class Old(typing.NamedTuple):
    """A template of a format 3 library.

    Attributes:
        identifier: Its ID.
        name: Its name.
        uploaded_at: When it was uploaded, as stored.
        content: Its file.
    """

    identifier: str
    name: str
    uploaded_at: str
    content: bytes


def write(directory: pathlib.Path, *names: str) -> list[Old]:
    """Creates a library with a template for each name, oldest first.

    Returns:
        The templates.
    """
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    templates = []
    database = stores.open_database(directory)
    with contextlib.closing(database):
        for statement in _CREATE:
            database.execute(statement)
        database.execute("BEGIN")
        for number, name in enumerate(names):
            content = f"file {number}".encode()
            old = Old(
                str(uuid.UUID(int=number + 1, version=4)),
                name,
                f"2026-01-01T{number // 3600:02}:{number // 60 % 60:02}:"
                f"{number % 60:02}.000000+00:00",
                content,
            )
            sha256 = stores.template(content).sha256
            path = stores.file_path(directory, sha256)
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            path.write_bytes(content)
            database.execute(
                "INSERT INTO files VALUES (?, ?)", (sha256, len(content))
            )
            database.execute(
                "INSERT INTO templates VALUES (?, ?, ?, ?, ?, ?)",
                (
                    old.identifier,
                    name,
                    old.uploaded_at,
                    json.dumps([]),
                    json.dumps([]),
                    sha256,
                ),
            )
            templates.append(old)
        database.execute("COMMIT")
        database.execute("PRAGMA user_version = 3")
    return templates
