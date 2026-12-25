"""Opens and reads the PDF that LibreOffice wrote, whatever is at its name."""

import os
import pathlib
import stat

MAX_RESULT_BYTES = 25 * 1024 * 1024


def read(path: pathlib.Path) -> bytes | None:
    """Reads a result that is an ordinary file, a PDF and not too large.

    Opening follows no link, and does not wait for anything.

    Returns:
        The PDF, or nothing.
    """
    try:
        handle = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(handle, "rb") as result:
            if not stat.S_ISREG(os.fstat(handle).st_mode):
                return None
            pdf = result.read(MAX_RESULT_BYTES + 1)
    except OSError:
        return None
    if len(pdf) > MAX_RESULT_BYTES or not pdf.startswith(b"%PDF-"):
        return None
    return pdf
