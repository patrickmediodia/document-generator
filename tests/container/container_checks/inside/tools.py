"""Lists the compilers and package managers that the image holds."""

import json
import os
import pathlib
import re
import shutil

PROGRAMS = frozenset(
    {"gcc", "g++", "cc", "clang", "tcc", "make", "ld", "node", "npm", "npx"}
    | {"uv", "uvx", "pip", "pip3"}
)
PACKAGE = re.compile(r"pip|pip[0-9.]+|.*\.whl|pip-.*\.dist-info")

SKIPPED = {pathlib.Path("/", name) for name in ("proc", "sys", "data")}

found = {name for name in PROGRAMS if shutil.which(name)}
for folder, folders, files in pathlib.Path("/").walk():
    folders[:] = [name for name in folders if folder / name not in SKIPPED]
    for name in folders + files:
        path = folder / name
        runs = path.is_file() and os.access(path, os.X_OK)
        if PACKAGE.fullmatch(name) or (name in PROGRAMS and runs):
            found.add(str(path))
print(json.dumps(sorted(found)))
