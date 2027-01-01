"""Runs simultaneous uploads, explicit saves and stored PDF reads over HTTP."""

import concurrent.futures
import contextlib
import dataclasses
import json
import re
import statistics
import time

from container_checks import api
from container_checks import documents
from container_checks import failures


def _upload(port: int, name: str) -> str:
    paragraphs = [f"<w:p><w:r><w:t>{name}</w:t></w:r></w:p>"]
    for index in range(20):
        if index and index % 4 == 0:
            paragraphs.append('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')
        paragraphs.append(
            "<w:p><w:r><w:t>Response {{item"
            + str(index)
            + "}}</w:t></w:r></w:p>"
        )
    content = documents.docx("".join(paragraphs))
    status, body = api.request(
        port, "POST", api.upload_path(name + ".docx"), content
    )
    failures.require(status == 201, f"load upload returned {status}")
    return "/api/templates/" + api.field(body, "id")


def _five_pages(pdf: bytes) -> bool:
    return (
        pdf.startswith(b"%PDF-")
        and len(re.findall(rb"/Type\s*/Page\b", pdf)) == 5
    )


def _preview(
    port: int, path: str, headers: dict[str, str], pause: float
) -> tuple[int, bytes]:
    with contextlib.closing(api.connect(port)) as connection:
        connection.request(
            "GET", path + "/preview", headers={"X-Preview": "1", **headers}
        )
        response = connection.getresponse()
        if not pause or response.status >= 400:
            return response.status, response.read()
        body = bytearray()
        while chunk := response.read(1024):
            body.extend(chunk)
            time.sleep(pause)
        return response.status, bytes(body)


@dataclasses.dataclass(frozen=True)
class Form:
    """A synthetic form and its reference blank PDF."""

    path: str
    answers: dict[str, str]
    blank: bytes


def prepare(port: int, name: str) -> Form:
    """Waits for the new form's real blank PDF.

    Returns:
        The form to read and fill.
    """
    path = _upload(port, name)
    status, body = api.request(port, "GET", path)
    data: object = json.loads(body)
    fields = data.get("fields") if isinstance(data, dict) else None
    answers: dict[str, str] = {}
    if isinstance(fields, list):
        for field in fields:
            match field:
                case {"id": str(key)}:
                    answers[key] = "Filled"
    failures.require(status == 200 and len(answers) == 20, "expected 20 fields")
    deadline = time.monotonic() + 60
    status, pdf = _preview(port, path, {}, 0)
    while status == 409 and time.monotonic() < deadline:
        time.sleep(0.25)
        status, pdf = _preview(port, path, {}, 0)
    failures.require(status == 200 and _five_pages(pdf), f"blank PDF: {status}")
    return Form(path, answers, pdf)


def _save(port: int, form: Form, kind: str) -> None:
    status, body = api.exchange(
        port,
        "POST",
        form.path + "/documents",
        json.dumps({"format": kind, "answers": form.answers}).encode(),
        "application/json",
    )
    valid = _five_pages(body) if kind == "pdf" else body.startswith(b"PK")
    failures.require(status == 200 and valid, f"{kind} save: {status}")


def _read(port: int, form: Form, kind: str, pause: float) -> str:
    headers = {"Range": "bytes=256-"} if kind == "range" else {}
    status, body = _preview(port, form.path, headers, pause)
    if status == 503 and api.field(body.decode(), "code") == "server_busy":
        return kind + "_busy"
    expected = (206, form.blank[256:]) if headers else (200, form.blank)
    failures.require((status, body) == expected, f"{kind} preview: {status}")
    return kind


def _run(port: int, form: Form, job: str, pause: float) -> tuple[str, float]:
    start = time.monotonic()
    if job.startswith("upload"):
        _upload(port, f"{job}-{pause}")
        job = "upload"
    elif job in ("word", "pdf"):
        _save(port, form, job)
    else:
        job = _read(port, form, job, pause)
    elapsed = time.monotonic() - start
    failures.require(elapsed < 60, f"{job} exceeded the page deadline")
    return job, elapsed


def burst(port: int, forms: list[Form], pause: float) -> None:
    """Starts twelve saves and two uploads alongside six full or range reads."""
    jobs = ["pdf", "pdf", "upload1", "upload2", *(["word"] * 8), "pdf", "pdf"]
    reads = ["full", "range"] * 3
    waits: dict[str, list[float]] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=20) as pool:
        pending = [
            pool.submit(_run, port, forms[i % 2], job, pause)
            for i, job in enumerate(jobs)
        ]
        while True:
            batch = [
                pool.submit(_run, port, forms[i % 2], job, pause)
                for i, job in enumerate(reads)
            ]
            for attempt in batch:
                kind, seconds = attempt.result()
                waits.setdefault(kind, []).append(seconds)
            if all(future.done() for future in pending):
                break
            time.sleep(0.1)
        for future in pending:
            kind, seconds = future.result()
            waits.setdefault(kind, []).append(seconds)
    for kind, values in sorted(waits.items()):
        print(
            f"{kind} count={len(values)} "
            f"median_s={statistics.median(values):.3f} max_s={max(values):.3f}"
        )
    failures.require(
        "full" in waits or "range" in waits, "no preview succeeded"
    )
