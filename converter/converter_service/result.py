"""Reads the PDF that LibreOffice wrote."""

import pathlib

MAX_RESULT_BYTES = 25 * 1024 * 1024


def read(path: pathlib.Path) -> bytes | None:
    """Reads a result that is a PDF of an accepted size.

    Returns:
        The PDF, or nothing.
    """
    try:
        with path.open("rb") as result:
            pdf = result.read(MAX_RESULT_BYTES + 1)
    except OSError:
        return None
    if len(pdf) > MAX_RESULT_BYTES or not pdf.startswith(b"%PDF-"):
        return None
    return pdf
