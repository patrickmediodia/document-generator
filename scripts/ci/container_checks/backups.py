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
        failures.CheckError: The answer is not a list.
    """
    answer: object = json.loads(
        api.request(app.port, "GET", "/api/templates")[1]
    )
    if not isinstance(answer, list):
        raise failures.CheckError("the list of templates is not a list")
    return sorted(str(item["name"]) for item in answer)


def _saves_outside_the_logs(app: stack.Stack) -> str:
    """Saves while the app runs, and looks for what the runtime kept.

    Returns:
        The new copy's name.
    """
    container = f"{app.project}-save"
    printed = app.backup("save", name=container).stdout
    described = app.docker("inspect", container).stdout
    logged = app.docker("logs", container, check=False)
    app.docker("rm", container)
    failures.require('"none"' in described, "the runtime keeps a log of backup")
    failures.require(
        "Saved copy" not in logged.stdout + logged.stderr,
        "what save printed is in the runtime's log",
    )
    name = printed.partition("Saved copy ")[2].partition(":")[0]
    failures.require(name, f"save did not name its copy: {printed}")
    app.backup("check", name)
    failures.report("AC-014", "saved while the app ran, outside the logs")
    return name


def saves_and_restores(app: stack.Stack) -> None:
    """Saves a copy, changes the library and restores the copy."""
    app.make_backup_folder()
    app.start()
    api.upload(app.port, "Saved.docx", documents.letter("{{saved}}"))
    saved = _names(app)
    name = _saves_outside_the_logs(app)
    api.upload(app.port, "Later.docx", documents.letter("{{later}}"))

    refused = app.backup("restore", name, check=False)
    failures.require(
        refused.returncode != 0 and "stop app" in refused.stdout,
        f"restore did not refuse while the app ran: {refused.stdout}",
    )
    failures.report("AC-019", "restore refuses while the app runs")

    app.compose("stop", "app")
    app.backup("restore", name)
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
