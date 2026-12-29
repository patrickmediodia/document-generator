"""Checks that templates survive updating and stopping the app."""

from collections.abc import Iterator
import concurrent.futures
import contextlib
import http.client
import io
import json
import pathlib
import re
import subprocess
import sys
import tarfile
import tempfile
import time

from container_checks import api
from container_checks import documents
from container_checks import failures
from container_checks import stack

# Older formats are of versions from before the first release, which the app
# does not open.
_FIRST_KEPT_FORMAT = 4


def _previous_folder(app: stack.Stack, revision: str) -> pathlib.Path:
    """Puts a revision's files in a second folder.

    A revision without a container cannot run one, so the present files then
    stand in for it, and only the change of folder is checked.

    Returns:
        The folder.

    Raises:
        failures.CheckError: There is no such revision.
    """
    known = subprocess.run(
        ["git", "rev-parse", "--verify", "--quiet", f"{revision}^{{commit}}"],
        cwd=app.source,
        capture_output=True,
        check=False,
    )
    failures.require(known.returncode == 0, f"unknown revision: {revision}")
    has_container = any(
        subprocess.run(
            ["git", "cat-file", "-e", f"{revision}:{name}"],
            cwd=app.source,
            capture_output=True,
            check=False,
        ).returncode
        == 0
        for name in stack.COMPOSE_FILES
    )
    if not has_container:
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
    folder = pathlib.Path(tempfile.mkdtemp(dir=app.scratch))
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
        "-f",
        str(stack.compose_file(folder)),
        "config",
        "--format",
        "json",
    ).stdout
    failures.require(
        api.field(answer, "name") == stack.OWN_PROJECT,
        "another folder gives the project, and its data, another name",
    )


def _health_answers(port: int) -> bool:
    """Asks the app whether it serves.

    Returns:
        True if anything answers the health check, whatever it says.
    """
    try:
        api.request(port, "GET", "/api/health")
    except OSError, http.client.HTTPException:
        return False
    return True


def _refuses_to_start(app: stack.Stack, reason: str) -> None:
    """Builds and starts this version on data that it must leave alone.

    Args:
        app: The test project, whose app is running.
        reason: What the log has to say.
    """
    app.compose("stop", "app")
    before = app.python_beside("data_digest.py")
    up = ("up", "--build", "--detach", "--wait", "--wait-timeout", "30")
    started = app.compose(*up, check=False)
    # `up --wait` can report success for an app that refused to start, so the
    # app is also asked, and what the runtime saw is printed if either did.
    answers = _health_answers(app.port)
    if started.returncode == 0 or answers:
        state = json.dumps(app.inspect()["State"], indent=2)
        print(f"The container's state and health:\n{state}", file=sys.stderr)
    logs = app.logs()
    app.compose("stop", "app")
    failures.require(started.returncode != 0, "the app started on this data")
    failures.require(not answers, "the app answers on this data")
    failures.require(reason in logs, f"the log does not say: {reason}")
    after = app.python_beside("data_digest.py")
    failures.require(after == before, "the data was changed")


# A limit that is not the default, set as the installed app's owner sets it.
_LIMIT_GB = "7"
_LIMIT_NAME = "DOCGEN_LIBRARY_LIMIT_GB"


def _env_file(folder: pathlib.Path) -> pathlib.Path:
    """Names the `.env` file that Compose reads for a version's folder.

    Returns:
        The file beside the Compose file.
    """
    return stack.compose_file(folder).with_name(".env")


@contextlib.contextmanager
def _copied_env(app: stack.Stack, previous: pathlib.Path) -> Iterator[None]:
    """Puts the earlier version's `.env` where this version reads it.

    Args:
        app: The test project.
        previous: The earlier version's folder.

    Raises:
        failures.CheckError: This checkout has a `.env` file of its own.
    """
    new = _env_file(app.source)
    try:
        with new.open("x") as file:
            file.write(_env_file(previous).read_text())
    except FileExistsError as error:
        raise failures.CheckError(
            f"{new} exists. Move it away while the containers are checked, or"
            " delete it if a check that was stopped left it there."
        ) from error
    try:
        yield
    finally:
        new.unlink()


def _library_limit(app: stack.Stack) -> str:
    """Reads the library's limit in the running app.

    Returns:
        The number of gigabytes.
    """
    command = ("exec", "-T", "app", "printenv", _LIMIT_NAME)
    return app.compose(*command).stdout.strip()


def _fill_library(app: stack.Stack, revision: str) -> pathlib.Path:
    """Starts a revision from a second folder and adds two templates.

    It has a `.env` file that sets the library's limit.

    Args:
        app: The test project.
        revision: The version to start.

    Returns:
        The second folder.
    """
    previous = _previous_folder(app, revision)
    _keeps_its_name(app, previous)
    _env_file(previous).write_text(f"{_LIMIT_NAME}={_LIMIT_GB}\n")
    app.start(source=previous)
    for number in (1, 2):
        content = documents.letter(f"{{{{field_{number}}}}}")
        api.upload(app.port, f"Kept {number}.docx", content)
    return previous


def _check_page(app: stack.Stack) -> None:
    """Checks the page and the script that sets its title."""
    status, page = api.request(app.port, "GET", "/")
    scripts = re.findall(r'<script [^>]*src="(/assets/[^"]+\.js)"', page)
    failures.require(
        status == 200 and '<div id="root">' in page and len(scripts) == 1,
        f"the page is not there when the start returns: {status}",
    )
    status, script = api.request(app.port, "GET", scripts[0])
    named = app.source / "frontend/src/app-name.json"
    name = json.loads(named.read_text("utf-8"))["appName"]
    failures.require(
        status == 200 and name in script,
        f"the page's script is missing or has the wrong app name: {status}",
    )


def keeps_templates(app: stack.Stack, revision: str) -> None:
    """Adds templates to an earlier version and reads them in this one.

    A library from before the first release is refused instead, and the
    templates of this revision are then checked to survive a change of folder.

    Args:
        app: The test project.
        revision: The version to update from.
    """
    previous = _fill_library(app, revision)
    version = int(app.python("data_version.py"))
    if version < _FIRST_KEPT_FORMAT:
        _refuses_to_start(
            app,
            "was made before version 0.1.0"
            if version == _FIRST_KEPT_FORMAT - 1
            else "was made by a test version of the app",
        )
        failures.report("AC-009", "data from before 0.1.0: refused, unchanged")
        app.compose("down", "--volumes")
        previous = _fill_library(app, "HEAD")
    before = app.python("library_state.py")
    failures.require(
        _library_limit(app) == _LIMIT_GB, "the `.env` file was not read"
    )
    with _copied_env(app, previous):
        app.start()
        limit = _library_limit(app)
    _check_page(app)
    failures.report("AC-004", "one command built the app and served its page")
    after = app.python("library_state.py")
    failures.require(before.startswith("2 "), f"expected 2 templates: {before}")
    failures.require(after == before, f"updating changed: {before} -> {after}")
    failures.report("AC-008", "updating from another folder kept 2 templates")
    failures.require(limit == _LIMIT_GB, f"updating set the limit to {limit}")
    failures.report("AC-008", "the copied `.env` file kept the library's limit")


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


def refuses_newer_data(app: stack.Stack) -> None:
    """Marks the data as written by a newer version, then starts the app."""
    version = app.python("data_version.py", "99")
    _refuses_to_start(app, "a newer version of the app wrote it")
    app.python_beside("data_version.py", version)
    failures.report("AC-008", "newer data: no start, a reason, nothing changed")
