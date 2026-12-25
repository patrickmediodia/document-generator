"""Checks that templates survive updating and stopping the app."""

import concurrent.futures
import io
import pathlib
import subprocess
import tarfile
import time

from container_checks import api
from container_checks import documents
from container_checks import failures
from container_checks import stack


def _previous_folder(app: stack.Stack, revision: str) -> pathlib.Path:
    """Puts a revision's files in a second folder.

    A revision without a container cannot run one, so the present files then
    stand in for it, and only the change of folder is checked.

    Returns:
        The folder.
    """
    has_container = subprocess.run(
        ["git", "cat-file", "-e", f"{revision}:compose.yaml"],
        cwd=app.source,
        capture_output=True,
        check=False,
    )
    if has_container.returncode != 0:
        print(
            f"     {revision} has no container, so this revision is started "
            "from a second folder instead.",
            flush=True,
        )
        revision = "HEAD"
    archive = subprocess.run(
        ["git", "archive", "--format=tar", revision],
        cwd=app.source,
        capture_output=True,
        check=True,
    )
    folder = app.scratch / "previous"
    with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as files:
        files.extractall(folder, filter="data")
    return folder


def _keeps_its_name(app: stack.Stack, folder: pathlib.Path) -> None:
    """Checks that the folder does not name the project, and so the data.

    Args:
        app: The test project.
        folder: A second folder with the app's files.
    """
    answer = app.docker(
        "compose",
        "--project-directory",
        str(folder),
        "-f",
        str(folder / "compose.yaml"),
        "config",
        "--format",
        "json",
    ).stdout
    failures.require(
        api.field(answer, "name") == stack.OWN_PROJECT,
        "another folder gives the project, and its data, another name",
    )


def keeps_templates(app: stack.Stack, revision: str) -> None:
    """Adds templates to an earlier version and reads them in this one.

    Args:
        app: The test project.
        revision: The version to update from.
    """
    previous = _previous_folder(app, revision)
    _keeps_its_name(app, previous)
    app.start(source=previous)
    for number in (1, 2):
        content = documents.letter(f"{{{{field_{number}}}}}")
        api.upload(app.port, f"Kept {number}.docx", content)
    before = app.python("library_state.py")
    app.start()
    status, page = api.request(app.port, "GET", "/")
    failures.require(
        status == 200 and "<title>Documents Generator</title>" in page,
        f"the page is not there when the start returns: {status}",
    )
    failures.report("AC-004", "one command built the app and served its page")
    after = app.python("library_state.py")
    failures.require(before.startswith("2 "), f"expected 2 templates: {before}")
    failures.require(after == before, f"updating changed: {before} -> {after}")
    failures.report("AC-008", "updating from another folder kept 2 templates")


# Longer than the 10 seconds after which a runtime kills a container by default.
_STOP_PAUSE_SECONDS = 15


def stop_waits_for_an_upload(app: stack.Stack) -> None:
    """Stops the app while an upload is half sent, then finishes the upload."""
    app.start()
    content = documents.letter("{{slow}}")
    connection = api.connect(app.port)
    connection.putrequest("POST", api.upload_path("Slow.docx"))
    connection.putheader("Content-Type", api.WORD_TYPE)
    connection.putheader("Content-Length", str(len(content)))
    connection.endheaders()
    connection.send(content[:100])
    time.sleep(1)
    with concurrent.futures.ThreadPoolExecutor() as pool:
        stopping = pool.submit(app.compose, "stop", "app")
        time.sleep(_STOP_PAUSE_SECONDS)
        failures.require(not stopping.done(), "stopping did not wait")
        connection.send(content[100:])
        status = connection.getresponse().status
        stopping.result()
    connection.close()
    failures.require(status == 201, f"the slow upload answered {status}")
    app.start()
    listed = api.request(app.port, "GET", "/api/templates")[1]
    failures.require('"Slow"' in listed, "the slow upload was not kept")
    failures.report("AC-010", "stopping waited for an upload, which was kept")


_NEWER = "a newer version of the app wrote it"


def refuses_newer_data(app: stack.Stack) -> None:
    """Marks the data as written by a newer version, then starts the app."""
    version = app.python("data_version.py", "99")
    app.compose("stop", "app")
    before = app.python_beside("data_digest.py")
    started = app.compose(
        "up", "--detach", "--wait", "--wait-timeout", "30", check=False
    )
    logs = app.logs()
    app.compose("stop", "app")
    failures.require(started.returncode != 0, "the app started on newer data")
    failures.require(_NEWER in logs, "the log does not say why")
    after = app.python_beside("data_digest.py")
    failures.require(after == before, "the newer data was changed")
    app.python_beside("data_version.py", version)
    failures.report("AC-008", "newer data: no start, a reason, nothing changed")
