"""Checks that the app stays up when checks use up the container's memory."""

import concurrent.futures
import pathlib

from container_checks import api
from container_checks import documents
from container_checks import failures
from container_checks import stack

# Too little for three heavy checks at once.
_SMALL = """\
services:
  app:
    mem_limit: 600m
    memswap_limit: 600m
"""


def _small_memory(app: stack.Stack) -> pathlib.Path:
    path = app.scratch / "small-memory.yaml"
    path.write_text(_SMALL)
    return path


def checks_end_and_the_app_stays(app: stack.Stack) -> None:
    """Uploads three heavy documents to an app with little memory."""
    app.start(override=_small_memory(app))
    started = app.inspect().get("State")
    content = documents.heavy()
    path = api.upload_path("Heavy.docx")
    with concurrent.futures.ThreadPoolExecutor() as pool:
        uploads = [
            pool.submit(api.request, app.port, "POST", path, content)
            for _ in range(3)
        ]
        answers = [upload.result() for upload in uploads]
    # A check that keeps its memory refuses the file too, as it has no field.
    failures.require(
        all(status == 422 for status, _ in answers),
        f"not every heavy upload was refused: {answers}",
    )
    codes = [api.field(body, "code") for _, body in answers]
    events = app.python("memory_events.py")
    failures.require(int(events) > 0, "the memory was never used up")
    now = app.inspect().get("State")
    failures.require(
        isinstance(started, dict)
        and isinstance(now, dict)
        and now.get("StartedAt") == started.get("StartedAt"),
        "the app restarted",
    )
    api.upload(app.port, "After.docx", documents.letter("{{after}}"))
    failures.report(
        "AC-007", f"out of memory {events} times: {codes}, next upload works"
    )
