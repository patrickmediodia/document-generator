"""Prints a digest of every file in the data folder, names included."""

import hashlib
import pathlib

digest = hashlib.sha256()
for path in sorted(pathlib.Path("/data").iterdir()):
    digest.update(path.name.encode() + b"\0" + path.read_bytes())
print(digest.hexdigest())
