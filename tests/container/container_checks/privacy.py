"""Checks that private files stay out of the image and of the log."""

from collections.abc import Iterator
import contextlib
import pathlib
import uuid

from container_checks import api
from container_checks import documents
from container_checks import failures
from container_checks import stack

# Where someone's own files could lie beside the sources.
_PLACES = ("backend/data", "backend/api/app", "frontend/src", ".")


@contextlib.contextmanager
def marked_files(source: pathlib.Path) -> Iterator[str]:
    """Puts marked files in the folders that an image is built from.

    Yields:
        The mark, which is in each file's name and content.
    """
    marker = f"docgen-marker-{uuid.uuid4().hex}"
    data = source / "backend" / "data"
    had_data = data.is_dir()
    data.mkdir(exist_ok=True)
    paths = [source / place / f"{marker}.docx" for place in _PLACES]
    try:
        for path in paths:
            path.write_text(marker)
        yield marker
    finally:
        for path in paths:
            path.unlink(missing_ok=True)
        if not had_data:
            data.rmdir()


def image_has_no_local_files(app: stack.Stack, marker: str) -> None:
    """Searches the built image for the marked files."""
    found = app.python_beside("find_marker.py", marker, user="0")
    failures.require(found == "0", f"{found} marked files are in the image")
    failures.report("INV-004", "no marked local file is in the image")


def image_names_no_sources(app: stack.Stack) -> None:
    """Looks in the served folder for the build's list of source files."""
    found = app.python_beside("find_manifest.py")
    failures.require(found == "0", "the image holds the build's manifest")
    failures.report("INV-004", "the served folder names no source file")


def logs_name_nothing(app: stack.Stack) -> None:
    """Uploads, refuses and deletes a marked file, then searches the log."""
    marker = f"Secret-{uuid.uuid4().hex}"
    content = documents.letter(f"{marker}-text {{{{{marker.lower()[:30]}}}}}")
    identifier = api.upload(app.port, f"{marker}.docx", content)
    api.request(app.port, "GET", f"/api/templates/{identifier}")
    api.request(app.port, "DELETE", f"/api/templates/{identifier}")
    for body, kind in ((marker.encode(), api.WORD_TYPE), (content, "text/x")):
        status = api.request(
            app.port, "POST", api.upload_path(f"{marker}.docx"), body, kind
        )[0]
        failures.require(status >= 400, f"a bad upload answered {status}")
    logs = app.logs()
    failures.require("startup complete" in logs, "the log was not read")
    named = [
        value
        for value in (marker, marker.lower()[:30], identifier)
        if value in logs
    ]
    failures.require(not named, f"the log names {named}")
    failures.report("AC-011", "the log holds no file name, text or ID")
