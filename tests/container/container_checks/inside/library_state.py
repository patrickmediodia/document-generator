"""Prints how many templates there are, and a digest of all that they hold."""

import hashlib
import pathlib
import sqlite3

_QUERY = (
    "SELECT templates.id, name, uploaded_at, fields, notices, sha256"
    " FROM templates JOIN versions ON versions.template_id = templates.id"
    " AND versions.number = templates.current_version ORDER BY templates.id"
)

connection = sqlite3.connect("file:/data/templates.sqlite3?mode=ro", uri=True)
rows = connection.execute(_QUERY).fetchall()
digest = hashlib.sha256()
for row in rows:
    digest.update(repr(row).encode())
    # A template without its file fails here.
    name = row[-1]
    digest.update(pathlib.Path("/data/files", name[:2], name).read_bytes())
print(len(rows), digest.hexdigest())
