"""Reads stored rows back as templates."""

import json
import sqlite3

from app import api_models
from app.library.database import sqlite_format


def template(row: tuple[str, str, str, str, str, str]) -> api_models.Template:
    """Reads a template from its ID, name, time, file, fields and notices.

    Returns:
        The template.

    Raises:
        ValueError: A value is not what a template can have.
    """
    identifier, name, uploaded_at, sha256, fields, notices = row
    return api_models.Template.model_validate(
        {
            "id": identifier,
            "name": name,
            "uploaded_at": uploaded_at,
            "sha256": sha256,
            "fields": json.loads(fields),
            "notices": json.loads(notices),
        }
    )


def unreadable_templates(connection: sqlite3.Connection) -> list[str]:
    """Names each row that does not read back as a whole template.

    Args:
        connection: A connection to a library of any format that can be opened.

    Returns:
        The number and ID of each such row. Nothing else that a row holds, as
        it is private.
    """
    query = sqlite_format.of(connection).every_file
    # Text arrives as bytes, so that one that is not UTF-8 fails its own row
    # and not the whole query.
    connection.text_factory = bytes
    unreadable = []
    for (
        number,
        identifier,
        name,
        uploaded_at,
        sha256,
        fields,
        notices,
    ) in connection.execute(query):
        try:
            template(
                (
                    identifier.decode(),
                    name.decode(),
                    uploaded_at.decode(),
                    sha256.decode(),
                    fields.decode(),
                    notices.decode(),
                )
            )
        except RecursionError, TypeError, ValueError:
            shown = identifier.decode(errors="replace")
            unreadable.append(f"row {number} (id {shown!r:.38})")
    connection.text_factory = str
    return unreadable
