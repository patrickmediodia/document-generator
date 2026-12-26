"""Prints the data's format version, then sets the one given, if any."""

import sqlite3
import sys

connection = sqlite3.connect("/data/templates.sqlite3")
print(connection.execute("PRAGMA user_version").fetchone()[0])
for version in sys.argv[1:]:
    connection.execute(f"PRAGMA user_version = {int(version)}")
connection.close()
