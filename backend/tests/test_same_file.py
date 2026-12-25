"""Tests that a file is stored once, and that its hash is shown."""

from concurrent import futures
import datetime
import hashlib
import pathlib
import shutil
import subprocess
import sys
import threading
import uuid

import documents
from fastapi import testclient
import httpx2
import pytest
import stores

from app import api_models
from app import storage

_OTHER = documents.docx(documents.paragraph("{{b}}"))


def _object(response: httpx2.Response) -> dict[str, object]:
    payload: object = response.json()
    assert isinstance(payload, dict)
    return {str(key): value for key, value in payload.items()}


def _summaries(client: testclient.TestClient) -> list[dict[str, object]]:
    templates = _object(client.get("/api/templates"))["templates"]
    assert isinstance(templates, list)
    return templates


def test_answers_a_stored_file_with_the_template_that_is_there(
    client: testclient.TestClient,
) -> None:
    """Checks that another name does not make another template."""
    first = stores.upload(client, filename="Offer.docx")

    again = stores.upload(client, filename="Offer copy.docx")

    assert (first.status_code, again.status_code) == (201, 200)
    assert _object(again) == _object(first)
    assert [item["name"] for item in _summaries(client)] == ["Offer"]


def test_stores_other_content_under_the_same_name(
    client: testclient.TestClient,
) -> None:
    """Checks that one changed byte gives another template."""
    # The last byte is part of the ZIP trailer, so the file is still accepted.
    changed = stores.LETTER[:-1] + bytes([stores.LETTER[-1] ^ 1])
    contents = [stores.LETTER, _OTHER, changed]

    statuses = [stores.upload(client, each).status_code for each in contents]

    assert statuses == [201, 201, 201]
    summaries = _summaries(client)
    assert [item["name"] for item in summaries] == ["a", "a", "a"]
    assert len({item["sha256"] for item in summaries}) == 3


@pytest.mark.skipif(shutil.which("sha256sum") is None, reason="no sha256sum")
def test_shows_the_hash_that_sha256sum_calculates(
    client: testclient.TestClient, tmp_path: pathlib.Path
) -> None:
    """Checks the hash against a common tool, in all three answers."""
    path = tmp_path / "letter.docx"
    path.write_bytes(stores.LETTER)
    expected = subprocess.run(
        ["sha256sum", str(path)], check=True, capture_output=True, text=True
    ).stdout.split()[0]

    created = _object(stores.upload(client))

    assert created["sha256"] == expected
    identifier = created["id"]
    stored = _object(client.get(f"/api/templates/{identifier}"))
    assert stored["sha256"] == expected
    assert [item["sha256"] for item in _summaries(client)] == [expected]


def test_forty_uploads_of_one_file_through_two_copies_store_one(
    data_directory: pathlib.Path,
) -> None:
    """Checks uploads at the same moment."""
    with (
        stores.client(data_directory) as one,
        stores.client(data_directory) as two,
    ):
        with futures.ThreadPoolExecutor(24) as pool:
            responses = list(
                pool.map(
                    lambda number: stores.upload((one, two)[number % 2]),
                    range(40),
                )
            )

        assert len(_summaries(one)) == 1

    assert sorted(response.status_code for response in responses) == (
        [200] * 39 + [201]
    )
    assert len({_object(response)["id"] for response in responses}) == 1
    assert not stores.unmatched(data_directory)


def test_uploads_and_deletions_of_one_file_at_once(
    client: testclient.TestClient, data_directory: pathlib.Path
) -> None:
    """Checks that every upload gets a whole template."""
    done = threading.Event()

    def delete_until_done() -> int:
        deleted = 0
        while not done.is_set():
            for item in _summaries(client):
                identifier = item["id"]
                response = client.delete(f"/api/templates/{identifier}")
                deleted += response.status_code == 204
        return deleted

    with futures.ThreadPoolExecutor(13) as pool:
        deleter = pool.submit(delete_until_done)
        try:
            responses = list(
                pool.map(lambda _: stores.upload(client), range(60))
            )
        finally:
            done.set()

    assert deleter.result() > 0
    for response in responses:
        assert response.status_code in (200, 201), response.text
        assert set(_object(response)) == {
            "id",
            "name",
            "uploaded_at",
            "sha256",
            "fields",
            "notices",
        }
    assert not stores.unmatched(data_directory)


def test_refuses_a_refused_file_every_time(
    client: testclient.TestClient,
) -> None:
    """Checks that the file is checked before the library is asked."""
    content = documents.docx(documents.paragraph("no field"))

    statuses = [stores.upload(client, content).status_code for _ in range(2)]

    assert statuses == [422, 422]
    assert not _summaries(client)


@pytest.mark.parametrize("path", ["/api/templates", "/api/templates/{}"])
def test_reports_a_template_without_a_hash_instead_of_hiding_it(
    client: testclient.TestClient, data_directory: pathlib.Path, path: str
) -> None:
    """Checks tables that are out of step."""
    identifier = _object(stores.upload(client))["id"]
    stores.query(data_directory, "DELETE FROM template_hashes")

    assert client.get(path.format(identifier)).status_code == 503


# Its own process, because the app's tests make theirs unreadable.
_COUNT_READS = """
import pathlib, sys
from app import storage

def bytes_read():
    return int(pathlib.Path("/proc/self/io").read_text().split()[1])

store = storage.TemplateStore(pathlib.Path(sys.argv[1]))
before = bytes_read()
listed = store.summaries()
print(len(listed), bytes_read() - before)
"""


@pytest.mark.skipif(
    not pathlib.Path("/proc/self/io").exists(), reason="counts reads on Linux"
)
def test_listing_does_not_read_the_stored_files(
    data_directory: pathlib.Path,
) -> None:
    """Checks that five templates of 5 MB are listed with less than 1 MB."""
    store = storage.TemplateStore(data_directory)
    store.prepare()
    for number in range(5):
        content = bytes([number]) * 5 * 1024 * 1024
        template = api_models.Template(
            id=uuid.uuid4(),
            name="Large",
            uploaded_at=datetime.datetime.now(datetime.UTC),
            sha256=hashlib.sha256(content).hexdigest(),
            fields=[],
            notices=[],
        )
        store.add(template, content)

    counted = subprocess.run(
        [sys.executable, "-c", _COUNT_READS, str(data_directory)],
        cwd=pathlib.Path(__file__).resolve().parents[1],
        check=True,
        capture_output=True,
        text=True,
    )

    listed, read = map(int, counted.stdout.split())
    assert listed == 5
    assert read < 1_000_000
