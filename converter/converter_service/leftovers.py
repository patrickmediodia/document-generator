"""Empties the places where a document can leave something."""

import shutil

from converter_service import conversion


def empty() -> None:
    """Removes the work of the last conversion."""
    shutil.rmtree(conversion.WORK, ignore_errors=True)
