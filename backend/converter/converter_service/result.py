"""Opens and reads the file that LibreOffice wrote, whatever is at its name."""

import os
import pathlib
import stat

MAX_RESULT_BYTES = 25 * 1024 * 1024
_MAX_PICTURE_BYTES = 128 * 1024


def read(path: pathlib.Path, *, picture: bool = False) -> bytes | None:
    """Reads a result that is a bounded ordinary file of the right kind.

    Opening follows no link, and does not wait for anything.

    Returns:
        The result, or nothing.
    """
    limit = _MAX_PICTURE_BYTES if picture else MAX_RESULT_BYTES
    signature = b"\x89PNG\r\n\x1a\n" if picture else b"%PDF-"
    try:
        handle = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(handle, "rb") as result:
            if not stat.S_ISREG(os.fstat(handle).st_mode):
                return None
            data = result.read(limit + 1)
    except OSError:
        return None
    if len(data) > limit or not data.startswith(signature):
        return None
    return data
