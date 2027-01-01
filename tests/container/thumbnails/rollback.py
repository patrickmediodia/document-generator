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

from thumbnails import png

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


def get_output(path: str, kind: str) -> tuple[int, bytes]:
    """Returns the status and bytes of a local preview request."""
    with contextlib.closing(api.connect(_PORT)) as connection:
        connection.request("GET", f"{path}/{kind}", headers={f"X-{kind}": "1"})
        response = connection.getresponse()
        return response.status, response.read()


def ready(path: str, kind: str) -> tuple[int, bytes]:
    """Returns the final response after waiting for idle preparation."""
    deadline = time.monotonic() + _WAIT_SECONDS
    while True:
        status, data = get_output(path, kind)
        if status != 409 or time.monotonic() >= deadline:
            return status, data
        time.sleep(1)


def preview(path: str) -> str:
    """Returns the digest of a prepared preview."""
    status, data = ready(path, "preview")
    check_pdf(status, data)
    return hashlib.sha256(data).hexdigest()


def thumbnail(path: str, expected: str) -> None:
    """Checks the PDF-only route absence or a full Letter thumbnail."""
    if expected == "absent":
        status, _ = get_output(path, "thumbnail")
        failures.require(status == 404, f"expected no thumbnail, got {status}")
    elif expected == "png":
        status, data = ready(path, "thumbnail")
        failures.require(status == 200, f"thumbnail response {status}")
        png.pixels(data, 396, 512)
    else:
        failures.require(expected == "skip", "unknown thumbnail expectation")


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


def downloads(path: str, body: str, shown: str) -> None:
    """Checks the Word answer and that the PDF differs from the preview."""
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
        hashlib.sha256(pdf).hexdigest() != shown, "received the preview"
    )


def _bin_and_restore(path: str, identifier: str) -> None:
    """Checks that binning hides the preview before restoring the letter."""
    failures.require(api.request(_PORT, "DELETE", path)[0] == 204, "bin failed")
    failures.require(
        get_output(path, "preview")[0] == 404,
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


def _check_previous(shown: str, previous: str, *, same_build: bool) -> None:
    """Requires the same build to keep a preview, and another to redo it."""
    if same_build:
        failures.require(shown == previous, "preview changed across restart")
    else:
        failures.require(shown != previous, "preview kept by another recipe")


def check(
    identifier: str,
    digest: str,
    pictures: str,
    previous: str = "",
    *,
    same_build: bool = True,
) -> None:
    """Checks preservation, binning, restore and both download formats."""
    path = "/api/templates/" + identifier
    shown = preview(path)
    if previous:
        _check_previous(shown, previous, same_build=same_build)
    thumbnail(path, pictures)
    _bin_and_restore(path, identifier)
    body = _check_original(path, digest)
    downloads(path, body, shown)
    failures.require(preview(path) == shown, "preview changed after restore")
    thumbnail(path, pictures)
    sys.stdout.write(f"{identifier} {digest} {shown}\n")


def main() -> None:
    """Adds a distinct upload and rechecks every earlier record."""
    wait_for_app()
    phase, mode, pictures, records = sys.argv[1:]
    text = phase + " {{reader}}"
    upload = documents.letter(text)
    if pictures != "skip":
        upload = documents.docx(
            f"<w:p><w:r><w:t>{text}</w:t></w:r></w:p>"
            '<w:sectPr><w:pgSz w:w="12240" w:h="15840"/></w:sectPr>'
        )
    identifier = api.upload(_PORT, phase + ".docx", upload)
    check(identifier, hashlib.sha256(upload).hexdigest(), pictures)
    for record in records.splitlines():
        template, digest, shown = record.split()
        check(
            template,
            digest,
            pictures,
            shown,
            same_build=mode == "packages",
        )


if __name__ == "__main__":
    main()
