"""Tests access and byte selection for stored previews."""

import asyncio
from collections.abc import Iterator
import pathlib
import re
from unittest import mock
import uuid

import bins
import documents
from fastapi import testclient
import httpx2
import prepared
import pytest
import stores

from app import api_models
from app import errors
from app.library import gallery
from app.library import gallery_generation
from app.processing import checking
from app.processing.pdf import converters

_PICTURE = {"X-Thumbnail": "1"}
_MARKER = {"X-Preview": "1"}
_PDF = b"%PDF-1.7\nblank\n%%EOF\n"


@pytest.fixture(name="path")
def _path(data_directory: pathlib.Path) -> str:
    return f"/api/templates/{prepared.ready(data_directory, _PDF)}/preview"


@pytest.fixture(name="preview", params=["preview", "thumbnail"])
def _preview(
    path: str, request: pytest.FixtureRequest
) -> tuple[str, dict[str, str]]:
    if request.param == "thumbnail":
        return path.replace("/preview", "/thumbnail"), _PICTURE
    return path, _MARKER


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
    assert prepared.PNG not in response.content
    assert "etag" not in response.headers


def test_read_and_check(
    preview: tuple[str, dict[str, str]], client: testclient.TestClient
) -> None:
    """A preview and display check need no converter."""
    path, marker = preview
    expected = prepared.PNG if marker == _PICTURE else _PDF
    with (
        mock.patch.object(checking.DocumentPrograms, "fill") as fill,
        mock.patch.object(converters.Converters, "prepare") as prepare,
    ):
        response = client.get(path, headers=marker)
        assert response.status_code == 200
        _private(response)
        assert response.content == expected
        assert response.headers["content-length"] == str(len(expected))
        if marker == _PICTURE:
            assert response.headers["content-type"] == "image/png"
            assert "accept-ranges" not in response.headers
        else:
            assert response.headers["content-type"] == "application/pdf"
            assert response.headers["accept-ranges"] == "bytes"
        tag = response.headers["etag"]
        assert re.fullmatch(r'"[a-zA-Z0-9_-]+"', tag)
        check = {**marker, "X-Preview-Check": tag}
        verified = client.get(path, headers=check)
        _private(verified)
        assert (verified.status_code, verified.content) == (204, b"")
        _refused(
            client.get(path, headers={**marker, "X-Preview-Check": '"old"'}),
            409,
            "preview_unavailable",
        )
        assert client.delete(path.rsplit("/", 1)[0]).status_code == 204
        for headers in (check, marker):
            _refused(
                client.get(path, headers=headers), 404, "template_not_found"
            )
        fill.assert_not_called()
        prepare.assert_not_called()


def test_thumbnail_ranges(path: str, client: testclient.TestClient) -> None:
    """Even matching ranges return one complete picture."""
    path = path.replace("/preview", "/thumbnail")
    tag = client.get(path, headers=_PICTURE).headers["etag"]
    for value in ("bytes=1-2", "bytes=-0"):
        headers = {**_PICTURE, "Range": value, "If-Range": tag}
        response = client.get(path, headers=headers)
        _private(response)
        assert (response.status_code, response.content) == (200, prepared.PNG)
        assert "content-range" not in response.headers
        assert response.headers["etag"] == tag
    _refused(
        client.get(
            path,
            headers={**_PICTURE, "Host": "127.0.0.1", "X-Preview-Check": tag},
        ),
        409,
        "preview_unavailable",
    )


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


def test_access(
    preview: tuple[str, dict[str, str]], client: testclient.TestClient
) -> None:
    """Only unambiguous requests from the local app may read."""
    path, marker = preview
    for name, value in (
        ("host", "foreign"),
        ("origin", "http://other"),
        ("origin", "https://localhost"),
        ("sec-fetch-site", "cross-site"),
        ("sec-fetch-site", "same-site"),
    ):
        _refused(
            client.get(path, headers={**marker, name: value}),
            403,
            "request_not_allowed",
        )
    for header in (
        ("host", "localhost"),
        ("origin", "http://localhost"),
        ("sec-fetch-site", "same-origin"),
    ):
        _refused(
            client.get(path, headers=[*marker.items(), header, header]),
            403,
            "request_not_allowed",
        )
    proxy = {
        **marker,
        "origin": "http://localhost:5173",
        "sec-fetch-site": "same-origin",
    }
    assert client.get(path, headers=proxy).content == (
        prepared.PNG if marker == _PICTURE else _PDF
    )
    assert (
        client.get(
            path + "/", headers=marker, follow_redirects=False
        ).status_code
        == 404
    )


def test_invalid_request(
    preview: tuple[str, dict[str, str]], client: testclient.TestClient
) -> None:
    """Reject ambiguous, malformed and answer-bearing preview requests."""
    path, marker = preview
    route = path.rsplit("/", 1)[1]
    check = ("X-Preview-Check", '"tag"')
    (header,) = marker.items()
    for headers in (
        [],
        [header, header],
        [(header[0], "2")],
        [check],
        [header, check, check],
        [header, check, ("Range", "bytes=0-")],
        [header, check, ("If-Range", '"a"')],
        [header, ("X-Preview-Check", "unquoted")],
    ):
        _refused(client.get(path, headers=headers), 422, "invalid_request")
    _refused(
        client.get(path + "?secret", headers=marker),
        422,
        "invalid_request",
    )
    _refused(
        client.request("GET", path, headers=marker, content=b"secret"),
        422,
        "invalid_request",
    )
    _refused(
        client.get(f"/api/templates/bad/{route}", headers=marker),
        422,
        "invalid_request",
    )
    _refused(
        client.get(f"/api/templates/{uuid.uuid4()}/{route}", headers=marker),
        404,
        "template_not_found",
    )


def test_lost_storage(
    preview: tuple[str, dict[str, str]], data_directory: pathlib.Path
) -> None:
    """Missing, damaged and stale records never trigger a new render."""
    path, marker = preview
    # Keep startup reconciliation from repairing the injected failures.
    with (
        mock.patch.object(gallery.Gallery, "run"),
        stores.client(data_directory) as client,
    ):
        record = (
            data_directory
            / "gallery"
            / (path.split("/")[-2] + (".png" if marker == _PICTURE else ".pdf"))
        )
        with mock.patch.object(
            gallery_generation, "generation", return_value=b"x" * 32
        ):
            _refused(
                client.get(path, headers=marker),
                409,
                "preview_unavailable",
            )
        with mock.patch.object(
            gallery_generation, "generation", side_effect=errors.StorageError
        ):
            _refused(
                client.get(path, headers=marker),
                503,
                "storage_unavailable",
            )
        record.write_bytes(record.read_bytes()[:-1])
        _refused(client.get(path, headers=marker), 409, "preview_unavailable")
        record.unlink()
        _refused(client.get(path, headers=marker), 409, "preview_unavailable")
        record.with_suffix(".lease").touch()
        _refused(client.get(path, headers=marker), 409, "preview_pending")
        if marker == _PICTURE:
            assert (
                client.get(
                    path.replace("/thumbnail", "/preview"), headers=_MARKER
                ).content
                == _PDF
            )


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
        assert asyncio.run(worker.run_once(prepared.fixed(None))) == 0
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
                    _refused(
                        client.get(
                            path.replace("/preview", "/thumbnail"),
                            headers=_PICTURE,
                        ),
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

        assert asyncio.run(worker.run_once(prepared.render(render))) == 1
        assert renders == 2
        assert client.get(paths[1], headers=_MARKER).content == _PDF


def _picture_status(
    client: testclient.TestClient, key: uuid.UUID, code: str
) -> None:
    path = f"/api/templates/{key}/thumbnail"
    for headers in (_PICTURE, {**_PICTURE, "X-Preview-Check": '"old"'}):
        _refused(client.get(path, headers=headers), 409, code)


type _Scan = tuple[gallery.Gallery, bins.Clock, testclient.TestClient]


@pytest.fixture(name="scan")
def _scan(data_directory: pathlib.Path) -> Iterator[_Scan]:
    with (
        mock.patch.object(gallery.Gallery, "run", autospec=True) as run,
        stores.client(data_directory) as client,
    ):
        worker = run.call_args.args[0]
        assert isinstance(worker, gallery.Gallery)
        clock = bins.Clock()
        worker.clock = clock
        yield worker, clock, client


def _fail_attempts(
    worker: gallery.Gallery,
    clock: bins.Clock,
    render: gallery.Render,
    attempts: int,
) -> None:
    for _ in range(attempts):
        clock.pass_days(1)
        asyncio.run(worker.run_once(render))
    if attempts == 3:
        clock.pass_days(1)


@pytest.mark.parametrize("attempts", [1, 3])
def test_blocked_picture(scan: _Scan, attempts: int) -> None:
    """Repairing a PDF cannot revive a deferred or exhausted picture."""
    worker, clock, client = scan
    key = worker.store.add(stores.template(stores.LETTER), stores.LETTER).id

    async def fail(
        identifier: uuid.UUID, _: bytes, publish: gallery.Publish | None
    ) -> bytes:
        if publish:
            assert await publish(_PDF)
        _picture_status(client, identifier, "preview_pending")
        return b""

    _fail_attempts(worker, clock, fail, attempts)
    (worker.directory / "gallery" / f"{key}.pdf").write_bytes(b"broken")

    async def repair(
        identifier: uuid.UUID, _: bytes, publish: gallery.Publish | None
    ) -> None:
        _picture_status(client, identifier, "preview_unavailable")
        assert publish and not await publish(_PDF)
        _picture_status(client, identifier, "preview_unavailable")

    assert asyncio.run(worker.run_once(repair)) == 1
    assert worker.read(key) == _PDF


@pytest.mark.parametrize("attempts", [1, 3])
def test_blocked_pdf(scan: _Scan, attempts: int) -> None:
    """A scan cannot queue a picture while its PDF retry is blocked."""
    worker, clock, client = scan
    first, second = sorted(
        worker.store.add(stores.template(data), data).id
        for data in (stores.LETTER, b"other")
    )

    async def export(identifier: uuid.UUID, _: bytes) -> bytes:
        return _PDF if identifier == first else b""

    _fail_attempts(worker, clock, prepared.render(export), attempts)
    (worker.directory / "gallery" / f"{first}.png").unlink()

    async def repair(
        identifier: uuid.UUID, _: bytes, publish: gallery.Publish | None
    ) -> bytes:
        assert identifier == first and publish is None
        _picture_status(client, second, "preview_unavailable")
        return prepared.PNG

    assert asyncio.run(worker.run_once(repair)) == 0
    assert worker.reader.pin(first, picture=True).content == prepared.PNG
