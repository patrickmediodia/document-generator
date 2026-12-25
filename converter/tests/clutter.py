"""Leaves what is hard to empty: depth, numbers, long names and odd kinds."""

import contextlib
import os
import pathlib
import socket
import time

_LONGEST = "n" * 255


def _wrap(name: str, times: int) -> None:
    """Puts what has that name inside as many folders, from the inside out.

    No path is ever long this way. AppArmor, which Docker uses, refuses a
    path of more than 8 KiB, but not a tree that deep.
    """
    outer = pathlib.Path("outer")
    for _ in range(times):
        outer.mkdir()
        pathlib.Path(name).rename(outer / name)
        outer.rename(name)


def deep(place: str, depth: int) -> dict[str, object]:
    """Makes folders inside one another, with a file at the bottom.

    Returns:
        Nothing to report.
    """
    os.chdir(place)
    pathlib.Path("d").mkdir()
    pathlib.Path("d", "bottom").write_bytes(b"x")
    _wrap("d", depth - 1)
    os.chdir("/")
    return {}


def _odd_entries() -> None:
    """Fills the current folder with kinds and modes that resist removal."""
    pathlib.Path(_LONGEST).write_bytes(b"x")
    pathlib.Path("line\nbreak").write_bytes(b"x")
    os.close(os.open(b"not\xffutf8", os.O_CREAT | os.O_WRONLY))
    os.mkfifo("pipe")
    socket.socket(socket.AF_UNIX).bind("socket")
    pathlib.Path("to-the-root").symlink_to("/")
    pathlib.Path("to-nothing").symlink_to("nothing")
    pathlib.Path("closed-file").touch(mode=0)
    for name, mode in (("closed", 0), ("read-only", 0o500), ("sticky", 0o1700)):
        folder = pathlib.Path(name)
        (folder / "inner").mkdir(parents=True)
        (folder / "inner" / "file").write_bytes(b"x")
        (folder / "inner").chmod(0)
        folder.chmod(mode)


def awkward(place: str, files: int) -> dict[str, object]:
    """Makes a path longer than any call takes, many files and odd entries.

    Returns:
        Nothing to report.
    """
    os.chdir(place)
    pathlib.Path("many").mkdir()
    for number in range(files):
        os.close(os.open(f"many/{number}", os.O_CREAT | os.O_WRONLY))
    pathlib.Path("odd").mkdir()
    os.chdir("odd")
    _odd_entries()
    os.chdir(place)
    pathlib.Path(_LONGEST).mkdir()
    os.chdir(_LONGEST)
    _odd_entries()
    os.chdir(place)
    _wrap(_LONGEST, 39)
    os.chdir("/")
    return {}


def fill(place: str, files: int, seconds: float) -> dict[str, object]:
    """Makes many names for one file, then waits.

    Returns:
        How many names there are.
    """
    first = pathlib.Path(place, "first")
    first.touch()
    made = 0
    with contextlib.suppress(OSError):
        for made in range(files):
            os.link(first, f"{place}/{made}")
    time.sleep(seconds)
    return {"made": made + 1}


def list_places() -> dict[str, object]:
    """Lists what lies in the places, beside this program's own folder.

    Returns:
        Up to five names for each place that holds something.
    """
    found: dict[str, object] = {}
    for place in ("/tmp", "/var/tmp", "/dev/shm", "/dev/mqueue", "/run/lock"):
        if pathlib.Path(place).is_dir():
            entries = pathlib.Path(place).iterdir()
            names = [entry.name for entry in entries if entry.name != "docgen"]
            if names:
                found[place] = names[:5]
    return {"found": found}
