"""Prints a digest of everything in the data folder, names included."""

import hashlib
import pathlib

DATA = pathlib.Path("/data")

digest = hashlib.sha256()
for path in sorted(DATA.rglob("*")):
    digest.update(str(path.relative_to(DATA)).encode() + b"\0")
    if path.is_file():
        digest.update(path.read_bytes())
print(digest.hexdigest())
