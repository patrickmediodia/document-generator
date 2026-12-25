"""Writes a folder laid out like the output of the frontend build."""

import pathlib

PAGE = "<!doctype html><title>Documents Generator</title>"
SCRIPT = "console.log('built');"


def write(directory: pathlib.Path) -> pathlib.Path:
    """Writes a page and its script.

    Args:
        directory: Where to write them. It is created.

    Returns:
        The folder.
    """
    (directory / "assets").mkdir(parents=True)
    (directory / "index.html").write_text(PAGE, encoding="utf-8")
    (directory / "assets" / "app.js").write_text(SCRIPT, encoding="utf-8")
    return directory
