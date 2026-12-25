"""Marks the data with the format version given as the argument."""

import sqlite3
import sys

connection = sqlite3.connect("/data/templates.sqlite3")
connection.execute(f"PRAGMA user_version = {int(sys.argv[1])}")
connection.close()
