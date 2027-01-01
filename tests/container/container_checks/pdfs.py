"""Checks that the whole app makes PDFs, with locked-down converters."""

import json
import time
import uuid

from container_checks import api
from container_checks import documents
from container_checks import failures
from container_checks import stack

_CONVERTERS = tuple(f"converter-{number}" for number in range(1, 5))
# A converter connects within a moment of the app's start.
_CONNECT_SECONDS = 60


def _template(app: stack.Stack) -> tuple[str, str]:
    """Uploads a template of one field.

    Returns:
        The template's ID and the field's.

    Raises:
        failures.CheckError: The template has no such field.
    """
    content = documents.letter("To convert for {{reader}}")
    identifier = api.upload(app.port, "Converted.docx", content)
    body = api.request(app.port, "GET", f"/api/templates/{identifier}")[1]
    match json.loads(body):
        case {"fields": [{"id": str(field)}]}:
            return identifier, field
    raise failures.CheckError(f"the template has no one field: {body[:200]}")


def _ask(
    app: stack.Stack, identifier: str, field: str, answer: str
) -> tuple[int, bytes]:
    return api.exchange(
        app.port,
        "POST",
        f"/api/templates/{identifier}/documents",
        json.dumps({"format": "pdf", "answers": {field: answer}}).encode(),
        "application/json",
    )


def _becomes_a_pdf(
    app: stack.Stack, identifier: str, field: str, answer: str
) -> None:
    """Asks until the converters have connected, and checks the PDF."""
    deadline = time.monotonic() + _CONNECT_SECONDS
    status, body = _ask(app, identifier, field, answer)
    while status == 503 and time.monotonic() < deadline:
        time.sleep(1)
        status, body = _ask(app, identifier, field, answer)
    failures.require(
        status == 200 and body.startswith(b"%PDF-"),
        f"no PDF: {status} {body[:200]!r}",
    )


def _locked_down(app: stack.Stack) -> None:
    """Checks how the runtime set up each converter.

    Raises:
        failures.CheckError: One is not locked down.
    """
    for service in _CONVERTERS:
        described = app.inspect(service)
        host, config = described.get("HostConfig"), described.get("Config")
        mounts = described.get("Mounts")
        if not (
            isinstance(host, dict)
            and isinstance(config, dict)
            and isinstance(mounts, list)
        ):
            raise failures.CheckError("docker inspect gave another shape")
        expected = {
            "NetworkMode": "none",
            "Privileged": False,
            "ReadonlyRootfs": True,
            "Memory": 1024**3,
            "MemorySwap": 1024**3,
            "PidsLimit": 64,
        }
        for key, value in expected.items():
            failures.require(
                host.get(key) == value, f"{service}: {key} is {host.get(key)}"
            )
        failures.require(not host.get("Init"), f"{service} has an init")
        failures.require(
            config.get("User") == "10001:10001", f"{service}: {config}"
        )
        folders = [(m.get("Destination"), m.get("RW")) for m in mounts]
        failures.require(
            folders == [("/run/converter", False)],
            f"{service} has other mounts: {mounts}",
        )
    failures.report("AC-014", "converters: no network, read-only, no init")


def _shares_folders(app: stack.Stack) -> None:
    """Checks that both sides of each converter's folder have `z`.

    Without it, SELinux can keep one side out. A computer without SELinux shows
    no such fault, so the setting itself is checked.

    Raises:
        failures.CheckError: One side lacks it.
    """
    sides = [("app", f"/run/{service}") for service in _CONVERTERS]
    sides += [(service, "/run/converter") for service in _CONVERTERS]
    for service, folder in sides:
        host = app.inspect(service).get("HostConfig")
        binds = host.get("Binds") if isinstance(host, dict) else None
        if not isinstance(binds, list):
            raise failures.CheckError(f"{service}: docker inspect has no Binds")
        # Each is `source:destination:options`.
        shared = [
            str(bind).split(":")[1]
            for bind in binds
            if "z" in str(bind).rpartition(":")[2].split(",")
        ]
        failures.require(
            folder in shared, f"{service}: {folder} lacks `z`: {binds}"
        )
    failures.report("AC-004", "both sides of each converter's folder have `z`")


def makes_a_pdf_on_a_first_start(app: stack.Stack) -> None:
    """Makes a PDF right after a start on new volumes, then removes them.

    Only the start that creates a volume copies the image's folder into it, so a
    fault of that copy can be gone after the next start.
    """
    app.start()
    identifier, field = _template(app)
    _becomes_a_pdf(app, identifier, field, "Somebody")
    failures.report("AC-003", "a PDF right after the first start")
    app.compose("down", "--volumes")


def makes_a_pdf(app: stack.Stack) -> None:
    """Makes PDFs without converters, with them and after they restart."""
    app.compose("down")
    app.start_app_alone()
    identifier, field = _template(app)
    status, body = _ask(app, identifier, field, "Nobody")
    failures.require(
        status == 503 and b"converter_unavailable" in body,
        f"without converters: {status} {body[:200]!r}",
    )
    failures.report("AC-012", "the app works without converters")

    app.start()
    answer = f"Marmalade-{uuid.uuid4().hex}"
    _becomes_a_pdf(app, identifier, field, answer)
    failures.report("AC-014", "the whole app made a PDF")
    _locked_down(app)
    _shares_folders(app)

    app.compose("restart", *_CONVERTERS)
    _becomes_a_pdf(app, identifier, field, answer)
    failures.report("AC-012", "PDFs work again after the converters restart")

    logs = app.compose("logs", "--no-color").stdout
    failures.require(answer not in logs, "a log holds an answer")
    found = app.python("search_data.py", answer)
    failures.require(found == "0", f"{found} files of the app hold an answer")
    failures.report("INV-001", "no answer is in a log or left in the app")
