"""Checks the shared synthetic library over loopback after each pair starts."""

import contextlib
import hashlib
import io
import json
import pathlib
import sys
import time
import zipfile

from container_checks import api
from container_checks import documents
from container_checks import failures

_PORT = 8000


def wait_for_app() -> None:
    """Waits up to a minute for the real app to serve requests.

    Raises:
        TimeoutError: The app never became healthy.
    """
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        try:
            if api.request(_PORT, "GET", "/api/health")[0] == 200:
                return
        except ConnectionRefusedError:
            pass
        time.sleep(1)
    raise TimeoutError("app startup")


def check_pdf(status: int, data: bytes) -> None:
    """Requires a complete PDF response."""
    failures.require(status == 200, f"PDF response {status}")
    failures.require(
        data.startswith(b"%PDF-") and data.rstrip().endswith(b"%%EOF"),
        "incomplete PDF",
    )


def get_preview(path: str) -> tuple[int, bytes]:
    """Returns the status and bytes of a local preview request."""
    with contextlib.closing(api.connect(_PORT)) as connection:
        connection.request("GET", path + "/preview", headers={"X-Preview": "1"})
        response = connection.getresponse()
        return response.status, response.read()


def preview(path: str) -> str:
    """Returns the digest of a prepared blank PDF."""
    deadline = time.monotonic() + 60
    while True:
        status, data = get_preview(path)
        if status != 409 or time.monotonic() >= deadline:
            check_pdf(status, data)
            return hashlib.sha256(data).hexdigest()
        time.sleep(1)


def downloads(path: str, body: str, blank: str) -> None:
    """Checks filled document responses.

    Raises:
        ValueError: The uploaded template lost its expected field.
    """
    template: object = json.loads(body)
    match template:
        case {"fields": [{"id": str(field)}]}:
            answers = {field: "PairAnswer"}
        case _:
            raise ValueError("expected one field")
    for kind in ("word", "pdf"):
        payload = json.dumps({"format": kind, "answers": answers}).encode()
        status, data = api.exchange(
            _PORT, "POST", path + "/documents", payload, "application/json"
        )
        if kind == "pdf":
            check_pdf(status, data)
            failures.require(
                hashlib.sha256(data).hexdigest() != blank,
                "received blank download",
            )
        else:
            failures.require(status == 200, f"Word response {status}")
            with zipfile.ZipFile(io.BytesIO(data)) as document:
                failures.require(
                    b"PairAnswer" in document.read("word/document.xml"),
                    "missing answer",
                )


def check(identifier: str, digest: str, previous: str = "") -> None:
    """Checks preservation, binning, restore and both download formats."""
    path = "/api/templates/" + identifier
    blank = preview(path)
    failures.require(
        not previous or blank == previous, "blank changed across restart"
    )
    failures.require(api.request(_PORT, "DELETE", path)[0] == 204, "bin failed")
    failures.require(
        get_preview(path)[0] == 404,
        "binned preview accessible",
    )
    restore = f"/api/recycle-bin/{identifier}/restore"
    failures.require(
        api.request(_PORT, "POST", restore)[0] == 200, "restore failed"
    )
    status, body = api.request(_PORT, "GET", path)
    failures.require(
        status == 200 and api.field(body, "sha256") == digest,
        "fingerprint changed",
    )
    source = pathlib.Path("/data/files", digest[:2], digest)
    failures.require(
        hashlib.sha256(source.read_bytes()).hexdigest() == digest,
        "original changed",
    )
    downloads(path, body, blank)
    failures.require(preview(path) == blank, "blank changed after restore")
    sys.stdout.write(f"{identifier} {digest} {blank}\n")


def main() -> None:
    """Adds a distinct upload and rechecks every earlier record."""
    wait_for_app()
    phase, records = sys.argv[1:]
    upload = documents.letter(phase + " {{reader}}")
    identifier = api.upload(_PORT, phase + ".docx", upload)
    check(identifier, hashlib.sha256(upload).hexdigest())
    for record in records.splitlines():
        template, digest, blank = record.split()
        check(template, digest, blank)


if __name__ == "__main__":
    main()
