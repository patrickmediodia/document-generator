"""Lists what this user can write outside the places given as arguments.

It also lists a place other than the data that is not in memory, and any
socket, as a container runtime's would be one.
"""

import json
import os
import pathlib
import stat
import sys

# The data comes first. The others must be in memory.
allowed = [pathlib.Path(argument) for argument in sys.argv[1:]]
found = []


def opens(target: pathlib.Path, flags: int) -> bool:
    """Tries to open a file, and writes nothing to it.

    Returns:
        True if it opened.
    """
    try:
        os.close(os.open(target, flags, 0o600))
    except OSError:
        return False
    return True


def is_allowed(target: pathlib.Path) -> bool:
    """Says whether a path is in an allowed place.

    Returns:
        True if it is.
    """
    return any(target.is_relative_to(place) for place in allowed)


MEMORY_TYPES = ("tmpfs", "mqueue")
for line in (
    pathlib.Path("/proc/self/mounts").read_text(encoding="utf-8").splitlines()
):
    _, place, kind = line.split()[:3]
    mounted = pathlib.Path(place)
    if mounted in allowed[1:] and kind not in MEMORY_TYPES:
        found.append(f"{place} is on {kind}, not in memory")

SKIPPED = {pathlib.Path("/proc"), pathlib.Path("/sys")}
for folder, folders, files in pathlib.Path("/").walk():
    folders[:] = [name for name in folders if folder / name not in SKIPPED]
    probe = folder / ".docgen-write-probe"
    if opens(probe, os.O_WRONLY | os.O_CREAT | os.O_EXCL):
        probe.unlink()
        if not is_allowed(folder):
            found.append(str(folder))
    for name in files:
        path = folder / name
        mode = path.lstat().st_mode
        regular = stat.S_ISREG(mode) and not is_allowed(path)
        if stat.S_ISSOCK(mode):
            found.append(f"socket {path}")
        elif regular and opens(path, os.O_WRONLY | os.O_APPEND):
            found.append(str(path))
print(json.dumps(found))
