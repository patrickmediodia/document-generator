"""Tests access and byte selection for the stored blank PDF."""

import asyncio
import pathlib
import re
from unittest import mock
import uuid

import documents
from fastapi import testclient
import httpx2
import pytest
import stores

from app import api_models
from app import errors
from app.library import gallery
from app.library import gallery_generation
from app.processing import checking
from app.processing.pdf import converters

_MARKER = {"X-Preview": "1"}
_PDF = b"%PDF-1.7\nblank\n%%EOF\n"


@pytest.fixture(name="path")
def _path(data_directory: pathlib.Path) -> str:
    store = stores.store(data_directory)
    store.prepare()
    saved = store.add(stores.template(stores.LETTER), stores.LETTER)
    worker = gallery.Gallery(store, data_directory)
    assert asyncio.run(worker.run_once(mock.AsyncMock(return_value=_PDF))) == 1
    return f"/api/templates/{saved.id}/preview"


def _private(response: httpx2.Response) -> None:
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["cross-origin-resource-policy"] == "same-origin"
    assert "content-disposition" not in response.headers
    assert "content-encoding" not in response.headers
    assert "access-control-allow-origin" not in response.headers


def _refused(response: httpx2.Response, status: int, code: str) -> None:
    _private(response)
    assert response.status_code == status
    assert (
        api_models.ErrorResponse.model_validate_json(
            response.content
        ).code.value
        == code
    )
    assert b"%PDF" not in response.content


def test_read_and_check(path: str, client: testclient.TestClient) -> None:
    """A preview and display check need no converter."""
    with (
        mock.patch.object(checking.DocumentPrograms, "fill") as fill,
        mock.patch.object(converters.Converters, "prepare") as prepare,
    ):
        response = client.get(path, headers=_MARKER)
        assert response.status_code == 200
        _private(response)
        assert response.content == _PDF
        assert response.headers["content-length"] == str(len(_PDF))
        assert response.headers["content-type"] == "application/pdf"
        assert response.headers["accept-ranges"] == "bytes"
        tag = response.headers["etag"]
        assert re.fullmatch(r'"[a-zA-Z0-9_-]+"', tag)
        check = {**_MARKER, "X-Preview-Check": tag}
        verified = client.get(path, headers=check)
        _private(verified)
        assert (verified.status_code, verified.content) == (204, b"")
        _refused(
            client.get(path, headers={**_MARKER, "X-Preview-Check": '"old"'}),
            409,
            "preview_unavailable",
        )
        assert client.delete(path.removesuffix("/preview")).status_code == 204
        for headers in (check, _MARKER):
            _refused(
                client.get(path, headers=headers), 404, "template_not_found"
            )
        fill.assert_not_called()
        prepare.assert_not_called()


def test_ranges(path: str, client: testclient.TestClient) -> None:
    """A single satisfiable interval returns only those bytes."""
    tag = client.get(path, headers=_MARKER).headers["etag"]
    for value, start, stop in (
        ("bytes=0-0", 0, 1),
        ("Bytes=1-3", 1, 4),
        ("bytes=5-", 5, len(_PDF)),
        ("bytes=-4", len(_PDF) - 4, len(_PDF)),
        ("bytes=3-999", 3, len(_PDF)),
        ("bytes=-999", 0, len(_PDF)),
        ("bytes=1-" + "9" * 5000, 1, len(_PDF)),
    ):
        response = client.get(
            path, headers={**_MARKER, "Range": value, "If-Range": tag}
        )
        _private(response)
        assert (response.status_code, response.content) == (
            206,
            _PDF[start:stop],
        )
        assert (
            response.headers["content-range"]
            == f"bytes {start}-{stop - 1}/{len(_PDF)}"
        )
        assert response.headers["content-length"] == str(stop - start)
        assert response.headers["content-type"] == "application/pdf"
        assert response.headers["etag"] == tag
        assert response.headers["accept-ranges"] == "bytes"
    for value in (
        f"bytes={len(_PDF)}-",
        "bytes=-0",
        "bytes=" + "9" * 5000 + "-",
    ):
        response = client.get(path, headers={**_MARKER, "Range": value})
        _refused(response, 416, "invalid_request")
        assert response.headers["content-range"] == f"bytes */{len(_PDF)}"


def test_ignore_ranges(path: str, client: testclient.TestClient) -> None:
    """Malformed ranges and stale or ambiguous validators give the full file."""
    interval = ("Range", "bytes=1-2")
    for extra in (
        [("Range", value)]
        for value in (
            "bytes=2-1",
            "items=2-3",
            "bytes=1-,3-4",
            "bytes=-",
            "bytes= 1-2",
            "bytes=1-2x",
        )
    ):
        response = client.get(path, headers=[*_MARKER.items(), *extra])
        assert (response.status_code, response.content) == (200, _PDF)
    tag = client.get(path, headers=_MARKER).headers["etag"]
    for extra in (
        [interval, interval],
        [interval, ("If-Range", tag), ("If-Range", tag)],
        *[
            [interval, ("If-Range", value)]
            for value in ('"old"', "W/" + tag, "Sun, 06 Nov 1994 08:49:37 GMT")
        ],
    ):
        response = client.get(path, headers=[*_MARKER.items(), *extra])
        assert (response.status_code, response.content) == (200, _PDF)
        assert "content-range" not in response.headers


def test_access(path: str, client: testclient.TestClient) -> None:
    """Only unambiguous requests from the local app may read."""
    for name, value in (
        ("host", "foreign"),
        ("origin", "http://other"),
        ("origin", "https://localhost"),
        ("sec-fetch-site", "cross-site"),
        ("sec-fetch-site", "same-site"),
    ):
        _refused(
            client.get(path, headers={**_MARKER, name: value}),
            403,
            "request_not_allowed",
        )
    for header in (
        ("host", "localhost"),
        ("origin", "http://localhost"),
        ("sec-fetch-site", "same-origin"),
    ):
        _refused(
            client.get(path, headers=[*_MARKER.items(), header, header]),
            403,
            "request_not_allowed",
        )
    proxy = {
        **_MARKER,
        "origin": "http://localhost:5173",
        "sec-fetch-site": "same-origin",
    }
    assert client.get(path, headers=proxy).content == _PDF
    assert (
        client.get(
            path + "/", headers=_MARKER, follow_redirects=False
        ).status_code
        == 404
    )


def test_invalid_request(path: str, client: testclient.TestClient) -> None:
    """Reject ambiguous, malformed and answer-bearing preview requests."""
    check = ("X-Preview-Check", '"tag"')
    marker = ("X-Preview", "1")
    for headers in (
        [],
        [marker, marker],
        [("X-Preview", "2")],
        [marker, check, check],
        [marker, check, ("Range", "bytes=0-")],
        [marker, check, ("If-Range", '"a"')],
        [marker, ("X-Preview-Check", "unquoted")],
    ):
        _refused(client.get(path, headers=headers), 422, "invalid_request")
    _refused(
        client.get(path + "?secret", headers=_MARKER), 422, "invalid_request"
    )
    _refused(
        client.request("GET", path, headers=_MARKER, content=b"secret"),
        422,
        "invalid_request",
    )
    _refused(
        client.get("/api/templates/bad/preview", headers=_MARKER),
        422,
        "invalid_request",
    )
    _refused(
        client.get(f"/api/templates/{uuid.uuid4()}/preview", headers=_MARKER),
        404,
        "template_not_found",
    )


def test_lost_storage(path: str, data_directory: pathlib.Path) -> None:
    """Missing, damaged and stale records never trigger a new render."""
    # Keep startup reconciliation from repairing the injected failures.
    with (
        mock.patch.object(gallery.Gallery, "run"),
        stores.client(data_directory) as client,
    ):
        record = data_directory / "gallery" / (path.split("/")[-2] + ".pdf")
        with mock.patch.object(
            gallery_generation, "generation", return_value=b"x" * 32
        ):
            _refused(
                client.get(path, headers=_MARKER), 409, "preview_unavailable"
            )
        with mock.patch.object(
            gallery_generation, "generation", side_effect=errors.StorageError
        ):
            _refused(
                client.get(path, headers=_MARKER), 503, "storage_unavailable"
            )
        record.write_bytes(record.read_bytes()[:-1])
        _refused(client.get(path, headers=_MARKER), 409, "preview_unavailable")
        record.unlink()
        _refused(client.get(path, headers=_MARKER), 409, "preview_unavailable")
        record.with_suffix(".lease").touch()
        _refused(client.get(path, headers=_MARKER), 409, "preview_pending")


def test_queued_upload(data_directory: pathlib.Path) -> None:
    """A second upload waits for the first render without a lease."""
    store = stores.store(data_directory)
    store.prepare()
    paths = []
    for name in ("First", "Second"):
        source = documents.docx(documents.paragraph(name))
        saved = store.add(stores.template(source, name), source)
        paths.append(f"/api/templates/{saved.id}/preview")
    paths.sort()
    with (
        mock.patch.object(gallery.Gallery, "run", autospec=True) as run,
        stores.client(data_directory) as client,
    ):
        worker = run.call_args.args[0]
        assert isinstance(worker, gallery.Gallery)
        assert (
            asyncio.run(worker.run_once(mock.AsyncMock(return_value=None))) == 0
        )
        for path in paths:
            _refused(
                client.get(path, headers=_MARKER), 409, "preview_unavailable"
            )
        renders = 0

        async def render(identifier: uuid.UUID, _: bytes) -> bytes:
            nonlocal renders
            renders += 1
            assert f"/api/templates/{identifier}/preview" == paths[renders - 1]
            if renders == 1:
                for path in paths:
                    _refused(
                        client.get(path, headers=_MARKER),
                        409,
                        "preview_pending",
                    )
                return b""
            _refused(
                client.get(paths[0], headers=_MARKER),
                409,
                "preview_unavailable",
            )
            return _PDF

        assert asyncio.run(worker.run_once(render)) == 1
        assert renders == 2
        assert client.get(paths[1], headers=_MARKER).content == _PDF
