"""Counts the files of the data and of /tmp that hold the text given."""

import pathlib
import stat
import sys

# The app's container has no folder for temporary files to ask Python for.
marker = sys.argv[1].encode()
count = 0
for place in ("/data", "/tmp"):
    for folder, _, files in pathlib.Path(place).walk():
        for name in files:
            path = folder / name
            if stat.S_ISREG(path.lstat().st_mode):
                count += marker in path.read_bytes()
print(count)
