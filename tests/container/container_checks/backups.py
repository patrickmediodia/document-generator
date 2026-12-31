"""Checks saving, checking and restoring as people run them."""

import json

from container_checks import api
from container_checks import documents
from container_checks import failures
from container_checks import stack


def _names(app: stack.Stack) -> list[str]:
    """Reads the names of the app's templates.

    Returns:
        The names, sorted.

    Raises:
        failures.CheckError: The answer has no list.
    """
    body = api.request(app.port, "GET", "/api/templates")[1]
    answer: object = json.loads(body)
    listed = answer.get("templates") if isinstance(answer, dict) else None
    if not isinstance(listed, list):
        raise failures.CheckError(f"no list of templates: {body[:200]}")
    return sorted(str(item["name"]) for item in listed)


def _keeps_no_log(app: stack.Stack) -> None:
    """Looks at a `backup` container that stays, for what the runtime kept."""
    container = f"{app.project}-kept"
    # Detached, because Compose on Podman does not return from a container that
    # stays and has no log.
    app.compose("run", "--detach", "--name", container, "backup", "check")
    app.docker("wait", container)
    described: object = json.loads(app.docker("inspect", container).stdout)
    logged = app.docker("logs", container, check=False)
    app.docker("rm", container)
    failures.require(
        '"Type": "none"' in json.dumps(described),
        "the runtime keeps a log of backup",
    )
    mounts = described[0]["Mounts"] if isinstance(described, list) else []
    places = sorted(mount["Destination"] for mount in mounts)
    failures.require(
        places == ["/backup", "/data"], f"backup sees other places: {places}"
    )
    failures.require(
        "is whole" not in logged.stdout + logged.stderr,
        "what check printed is in the runtime's log",
    )


def _saves_while_the_app_runs(app: stack.Stack) -> str:
    """Saves, and checks the copy.

    Returns:
        The new copy's name.
    """
    printed = app.backup("save").stdout
    name = printed.partition("Saved copy ")[2].partition(":")[0]
    failures.require(name, f"save did not name its copy: {printed}")
    app.backup("check", name)
    _keeps_no_log(app)
    failures.report("AC-014", "saved while the app ran, with no log kept")
    return name


def saves_and_restores(app: stack.Stack) -> None:
    """Saves a copy, changes the library and restores the copy."""
    app.make_backup_folder()
    app.start()
    api.upload(app.port, "Saved.docx", documents.letter("{{saved}}"))
    saved = _names(app)
    name = _saves_while_the_app_runs(app)
    api.upload(app.port, "Later.docx", documents.letter("{{later}}"))

    refused = app.backup("restore", name, check=False)
    failures.require(
        refused.returncode != 0 and "stop app" in refused.stdout,
        f"restore did not refuse while the app ran: {refused.stdout}",
    )
    failures.report("AC-019", "restore refuses while the app runs")

    app.compose("stop", "app")
    running = app.compose("ps", "--services", "--status", "running").stdout
    failures.require("converter-1" in running, "no converter is running")
    # The command that the guide gives for a library that `save` refuses.
    copy = """
import shutil
import sys

def exclude(path, names):
    gallery = {
        "gallery", "gallery.owner", "gallery.key",
        "gallery.key.part", "gallery.retired",
    }
    return gallery if path == "/data" else set()

shutil.copytree("/data", sys.argv[1], symlinks=True, ignore=exclude)
"""
    folder = "/backup/library-before-restore"
    app.compose(
        "run",
        "--rm",
        "-T",
        "--entrypoint",
        "python",
        "backup",
        "-c",
        copy,
        folder,
    )
    listing = ("run", "--rm", "-T", "--entrypoint", "ls", "backup", "-A")
    kept = app.compose(*listing, folder).stdout.split()
    failures.require(
        sorted(kept) == ["files", "templates.sqlite3"],
        f"the stopped app's library was copied out as: {kept}",
    )
    restored = app.backup("restore", name).stdout
    replaced = f"It replaced {len(saved) + 1} templates."
    failures.require(replaced in restored, f"restore said: {restored}")
    app.start()
    failures.require(
        _names(app) == saved, f"restored {_names(app)}, not {saved}"
    )
    failures.report("AC-015", "the copy took the library's place")


def never_downloads(app: stack.Stack) -> None:
    """Runs `backup` where the app's image was never built."""
    other = app.sibling("unbuilt")
    result = other.backup("save", check=False)
    other.remove()
    said = (result.stdout + result.stderr).lower()
    failures.require(result.returncode != 0, "backup ran without an image")
    failures.require(
        "pulling" not in said and "trying to pull" not in said,
        f"backup looked for an image to download: {said[-500:]}",
    )
    failures.report("AC-019", "backup never downloads an image")


def starts_on_a_full_disk(app: stack.Stack) -> None:
    """Fills a small disk under a library, then starts the app on it."""
    found = app.python_on_a_small_disk("full_disk.py")
    failures.require(found == "ok", found)
    failures.report("AC-009", "on a full disk: starts, lists, says why")
