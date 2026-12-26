"""Counts the files whose name or content holds the mark given as argument."""

import pathlib
import stat
import sys

marker = sys.argv[1]
SKIPPED = {pathlib.Path("/", name) for name in ("proc", "sys", "dev", "data")}
count = 0
for folder, folders, files in pathlib.Path("/").walk():
    folders[:] = [name for name in folders if folder / name not in SKIPPED]
    for name in files:
        path = folder / name
        regular = stat.S_ISREG(path.lstat().st_mode)
        if marker in name or (regular and marker.encode() in path.read_bytes()):
            count += 1
print(count)
