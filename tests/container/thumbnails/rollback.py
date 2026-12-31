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
_WAIT_SECONDS = 60
_ANSWER = "PairAnswer"


def wait_for_app() -> None:
    """Waits up to a minute for the real app to serve requests.

    Raises:
        TimeoutError: The app never became healthy.
    """
    deadline = time.monotonic() + _WAIT_SECONDS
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
    deadline = time.monotonic() + _WAIT_SECONDS
    while True:
        status, data = get_preview(path)
        if status != 409 or time.monotonic() >= deadline:
            check_pdf(status, data)
            return hashlib.sha256(data).hexdigest()
        time.sleep(1)


def _field_id(body: str) -> str:
    """Returns the sole field ID of the uploaded letter.

    Raises:
        ValueError: The uploaded template lost its expected field.
    """
    template: object = json.loads(body)
    match template:
        case {"fields": [{"id": str(field)}]}:
            return field
        case _:
            raise ValueError("expected one field")


def _download(path: str, field: str, kind: str) -> tuple[int, bytes]:
    """Returns the response for a filled copy in the requested format."""
    payload = json.dumps({"format": kind, "answers": {field: _ANSWER}})
    return api.exchange(
        _PORT, "POST", path + "/documents", payload.encode(), "application/json"
    )


def downloads(path: str, body: str, blank: str) -> None:
    """Checks the Word answer and that the PDF differs from the blank."""
    field = _field_id(body)
    status, word = _download(path, field, "word")
    failures.require(status == 200, f"Word response {status}")
    with zipfile.ZipFile(io.BytesIO(word)) as document:
        failures.require(
            _ANSWER.encode() in document.read("word/document.xml"),
            "missing answer",
        )

    status, pdf = _download(path, field, "pdf")
    check_pdf(status, pdf)
    failures.require(
        hashlib.sha256(pdf).hexdigest() != blank, "received blank download"
    )


def _bin_and_restore(path: str, identifier: str) -> None:
    """Checks that binning hides the preview before restoring the letter."""
    failures.require(api.request(_PORT, "DELETE", path)[0] == 204, "bin failed")
    failures.require(
        get_preview(path)[0] == 404,
        "binned preview accessible",
    )
    restore = f"/api/recycle-bin/{identifier}/restore"
    failures.require(
        api.request(_PORT, "POST", restore)[0] == 200, "restore failed"
    )


def _check_original(path: str, digest: str) -> str:
    """Returns the restored template after verifying its source on disk."""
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
    return body


def check(identifier: str, digest: str, previous: str = "") -> None:
    """Checks preservation, binning, restore and both download formats."""
    path = "/api/templates/" + identifier
    blank = preview(path)
    failures.require(
        not previous or blank == previous, "blank changed across restart"
    )
    _bin_and_restore(path, identifier)
    body = _check_original(path, digest)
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
