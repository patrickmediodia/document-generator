"""Counts the files of the data and of /tmp that hold the text given."""

import pathlib
import stat
import sys
import tempfile

marker = sys.argv[1].encode()
count = 0
for place in ("/data", tempfile.gettempdir()):
    for folder, _, files in pathlib.Path(place).walk():
        for name in files:
            path = folder / name
            if stat.S_ISREG(path.lstat().st_mode):
                count += marker in path.read_bytes()
print(count)
