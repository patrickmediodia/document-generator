"""Prints how many templates there are, and a digest of all that they hold."""

import hashlib
import sqlite3

connection = sqlite3.connect("file:/data/templates.sqlite3?mode=ro", uri=True)
digest = hashlib.sha256()
rows = connection.execute("SELECT * FROM templates ORDER BY id").fetchall()
for row in rows:
    digest.update(repr(row).encode())
print(len(rows), digest.hexdigest())
