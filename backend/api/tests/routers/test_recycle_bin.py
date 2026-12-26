"""Tests deleting to the recycle bin, restoring and deleting for good."""

import asyncio
from collections.abc import Callable, Iterator
from concurrent import futures
import contextlib
import datetime
import logging
import pathlib
import threading
import time
import uuid

import apps
import bins
import converter_stand_in
import documents
from fastapi import testclient
import httpx2
import pytest
import stores

from app import api_models
from app import errors
from app.library import file_folder
from app.library import template_names
from app.processing import checking


def _document(name: str) -> bytes:
    return documents.docx(documents.paragraph(f"{{{{{name}}}}}"))


_FIRST = _document("a")
_SECOND = _document("b")
_THIRD = _document("c")


@pytest.fixture(name="clock")
def _clock() -> bins.Clock:
    return bins.Clock()


@pytest.fixture(name="client")
def _client(
    data_directory: pathlib.Path, clock: bins.Clock
) -> Iterator[testclient.TestClient]:
    application = apps.create(data_directory, clock)
    with testclient.TestClient(
        application, base_url="http://localhost"
    ) as client:
        yield client


def _add(
    client: testclient.TestClient,
    content: bytes = _FIRST,
    name: str = "Invoice",
) -> api_models.Template:
    response = stores.upload(client, content, f"{name}.docx")
    assert response.status_code == 201, response.text
    return api_models.Template.model_validate(response.json())


def _delete(client: testclient.TestClient, identifier: uuid.UUID) -> None:
    response = client.delete(f"/api/templates/{identifier}")
    assert (response.status_code, response.content) == (204, b"")


def _bin(client: testclient.TestClient) -> list[api_models.DeletedTemplate]:
    response = client.get("/api/recycle-bin")
    assert response.status_code == 200, response.text
    return api_models.RecycleBin.model_validate(response.json()).templates


def _names(client: testclient.TestClient) -> list[str]:
    listed = api_models.TemplateList.model_validate(
        client.get("/api/templates").json()
    )
    return sorted(template.name for template in listed.templates)


def _restore(
    client: testclient.TestClient, identifier: uuid.UUID
) -> httpx2.Response:
    return client.post(f"/api/recycle-bin/{identifier}/restore")


def _delete_for_good(
    client: testclient.TestClient, identifier: uuid.UUID
) -> httpx2.Response:
    return client.delete(f"/api/recycle-bin/{identifier}")


type _Action = Callable[[testclient.TestClient, uuid.UUID], httpx2.Response]


def _code(response: httpx2.Response) -> tuple[int, object]:
    body: object = response.json()
    assert isinstance(body, dict)
    return response.status_code, body["code"]


def test_deleting_moves_a_template_to_the_bin(
    client: testclient.TestClient,
    data_directory: pathlib.Path,
    clock: bins.Clock,
) -> None:
    """Checks the gallery, the bin's entry, and that the file stays."""
    template = _add(client)
    clock.pass_days(1)

    _delete(client, template.id)

    assert not _names(client)
    assert _bin(client) == [
        api_models.DeletedTemplate(
            id=template.id,
            name="Invoice",
            deleted_at=clock.time,
            days_left=30,
            size=len(_FIRST),
            sha256=template.sha256,
        )
    ]
    assert not stores.templates_without_their_file(data_directory)
    assert stores.file_path(data_directory, template.sha256).exists()


def test_deleting_again_changes_nothing(
    client: testclient.TestClient, clock: bins.Clock
) -> None:
    """Checks that the days and the time of deletion stay."""
    template = _add(client)
    _delete(client, template.id)
    before = _bin(client)
    clock.pass_days(3)

    _delete(client, template.id)

    assert _bin(client) == before


def test_the_bin_lists_the_last_deleted_first(
    client: testclient.TestClient, clock: bins.Clock
) -> None:
    """Checks the order."""
    first = _add(client, _FIRST, "First")
    second = _add(client, _SECOND, "Second")
    third = _add(client, _THIRD, "Third")
    for template in (second, third, first):
        clock.pass_days(1)
        _delete(client, template.id)

    assert [entry.name for entry in _bin(client)] == [
        "First",
        "Third",
        "Second",
    ]


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("DELETE", "/api/templates/{}"),
        ("DELETE", "/api/recycle-bin/{}"),
        ("POST", "/api/recycle-bin/{}/restore"),
    ],
)
def test_knows_nothing_of_an_unknown_template(
    client: testclient.TestClient, method: str, path: str
) -> None:
    """Checks each operation that takes an ID."""
    response = client.request(method, path.format(uuid.uuid4()))

    assert _code(response) == (404, "template_not_found")


def test_restoring_brings_back_the_same_template(
    client: testclient.TestClient, clock: bins.Clock
) -> None:
    """Checks ID, date and fields, and that restoring again says the same."""
    template = _add(client)
    _delete(client, template.id)
    clock.pass_days(2)

    restored = _restore(client, template.id)
    again = _restore(client, template.id)

    for response in (restored, again):
        assert response.status_code == 200
        assert api_models.Template.model_validate(response.json()) == template
    assert _names(client) == ["Invoice"]
    assert not _bin(client)


def test_restoring_finds_a_free_name(client: testclient.TestClient) -> None:
    """Checks two templates of one name in the bin, and one in the gallery."""
    first = _add(client, _FIRST)
    _delete(client, first.id)
    second = _add(client, _SECOND)
    assert second.name == "Invoice"
    _delete(client, second.id)
    third = _add(client, _THIRD)

    names = [
        api_models.Template.model_validate(
            _restore(client, identifier).json()
        ).name
        for identifier in (first.id, second.id)
    ]

    assert names == ["Invoice (2)", "Invoice (3)"]
    assert third.name == "Invoice"
    assert _names(client) == ["Invoice", "Invoice (2)", "Invoice (3)"]


def test_a_restored_name_that_is_free_stays(
    client: testclient.TestClient,
) -> None:
    """Checks that a number stays only where one is needed."""
    template = _add(client)
    _delete(client, template.id)

    restored = _restore(client, template.id)

    assert api_models.Template.model_validate(restored.json()).name == (
        "Invoice"
    )


def test_delete_for_good_removes_the_template_and_its_file(
    client: testclient.TestClient, data_directory: pathlib.Path
) -> None:
    """Checks the rows, the file, and what asking again says."""
    template = _add(client)
    kept = _add(client, _SECOND, "Kept")
    _delete(client, template.id)

    response = _delete_for_good(client, template.id)

    assert (response.status_code, response.content) == (204, b"")
    assert not _bin(client)
    assert not stores.file_path(data_directory, template.sha256).exists()
    assert stores.file_path(data_directory, kept.sha256).exists()
    assert not stores.leftovers(data_directory)
    for again in (
        _delete_for_good(client, template.id),
        _restore(client, template.id),
        client.get(f"/api/templates/{template.id}"),
    ):
        assert _code(again) == (404, "template_not_found")


@pytest.mark.parametrize("restored", [False, True], ids=["new", "restored"])
def test_delete_for_good_never_takes_from_the_gallery(
    client: testclient.TestClient, restored: bool
) -> None:
    """Checks a template that was never deleted, and one that is back."""
    template = _add(client)
    if restored:
        _delete(client, template.id)
        assert _restore(client, template.id).status_code == 200

    response = _delete_for_good(client, template.id)

    assert _code(response) == (404, "template_not_found")
    assert client.get(f"/api/templates/{template.id}").status_code == 200


@pytest.mark.parametrize("taken", [False, True], ids=["free", "taken"])
def test_the_same_file_is_offered_for_restoring(
    client: testclient.TestClient,
    data_directory: pathlib.Path,
    clock: bins.Clock,
    taken: bool,
) -> None:
    """Checks that nothing is added, and what the answer says."""
    template = _add(client)
    _delete(client, template.id)
    present = _add(client, _SECOND) if taken else None
    deleted_at = clock.time
    clock.pass_days(1)

    response = stores.upload(client, _FIRST, "Invoice copy.docx")

    assert response.status_code == 200
    body = api_models.StoredTemplate.model_validate(response.json())
    assert (body.id, body.name) == (template.id, "Invoice")
    assert body.deleted_at == deleted_at
    assert body.same_name == (
        present and api_models.TemplateName(id=present.id, name="Invoice")
    )
    assert [entry.id for entry in _bin(client)] == [template.id]
    assert len(stores.query(data_directory, "SELECT * FROM versions")) == (
        2 if taken else 1
    )


def test_a_file_in_the_gallery_is_answered_without_a_deletion(
    client: testclient.TestClient,
) -> None:
    """Checks that the answer for a file in the gallery says nothing more."""
    _add(client)

    response = stores.upload(client, _FIRST)

    body: object = response.json()
    assert isinstance(body, dict)
    assert not {"deleted_at", "same_name"} & set(body)


def test_uploading_repairs_the_file_of_a_template_in_the_bin(
    client: testclient.TestClient, data_directory: pathlib.Path
) -> None:
    """Checks that a damaged file is written again, also in the bin."""
    template = _add(client)
    _delete(client, template.id)
    stores.file_path(data_directory, template.sha256).write_bytes(b"damaged")

    assert stores.upload(client, _FIRST).status_code == 200

    assert not stores.templates_without_their_file(data_directory)


def _wait_for_converter(client: testclient.TestClient) -> None:
    path = f"/api/templates/{uuid.UUID(int=0)}/pdfs"
    deadline = time.monotonic() + 5
    while client.post(path, json={"answers": {}}).status_code == 503:
        assert time.monotonic() < deadline, "No converter is connected."
        time.sleep(0.01)


@pytest.mark.parametrize("taken", [False, True], ids=["free", "taken"])
def test_cannot_be_opened_or_filled(
    data_directory: pathlib.Path, taken: bool
) -> None:
    """Checks the code of its own, and the template that has the name now."""
    with converter_stand_in.Folders(1) as folders:
        application = apps.create(
            data_directory, converter_folders=folders.paths
        )
        with (
            testclient.TestClient(
                application, base_url="http://localhost"
            ) as client,
            converter_stand_in.converting(folders.paths[0]),
        ):
            _wait_for_converter(client)
            template = _add(client)
            _delete(client, template.id)
            present = _add(client, _SECOND) if taken else None
            address = f"/api/templates/{template.id}"
            answers: dict[str, object] = {"answers": {}}

            responses = [
                client.get(address),
                client.post(f"{address}/documents", json=answers),
                client.post(f"{address}/pdfs", json=answers),
            ]

    expected: dict[str, object] = {
        "code": "template_in_recycle_bin",
        "message": "This template is in the recycle bin.",
    }
    if present:
        expected["same_name"] = {"id": str(present.id), "name": "Invoice"}
    for response in responses:
        assert response.status_code == 404
        assert response.json() == expected


def test_a_fill_that_has_started_finishes(
    client: testclient.TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks a template that is deleted for good while it is filled."""
    template = _add(client)
    real = checking.DocumentPrograms.find_fields

    async def deleted_meanwhile(
        programs: checking.DocumentPrograms, content: bytes
    ) -> object:
        await asyncio.to_thread(_delete, client, template.id)
        removed = await asyncio.to_thread(_delete_for_good, client, template.id)
        assert removed.status_code == 204
        return await real(programs, content)

    monkeypatch.setattr(
        checking.DocumentPrograms, "find_fields", deleted_meanwhile
    )

    response = client.post(
        f"/api/templates/{template.id}/documents", json={"answers": {}}
    )

    assert response.status_code == 200


@pytest.mark.parametrize("gone", [False, True], ids=["binned", "gone"])
def test_a_file_that_goes_while_it_is_read_is_not_called_damaged(
    client: testclient.TestClient,
    data_directory: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    gone: bool,
) -> None:
    """Checks a template that is deleted before its file is read."""
    template = _add(client)
    store = stores.store(data_directory)
    real = file_folder.FileFolder.read

    def deleted_first(
        folder: file_folder.FileFolder, sha256: str, size: int
    ) -> bytes | None:
        monkeypatch.setattr(file_folder.FileFolder, "read", real)
        bins.of(store).move(template.id)
        if gone:
            bins.of(store).delete_for_good(template.id)
            return real(folder, sha256, size)
        return None

    monkeypatch.setattr(file_folder.FileFolder, "read", deleted_first)

    response = client.post(
        f"/api/templates/{template.id}/documents", json={"answers": {}}
    )

    assert _code(response) == (
        404,
        "template_not_found" if gone else "template_in_recycle_bin",
    )


def test_counts_toward_the_limit(data_directory: pathlib.Path) -> None:
    """Checks that only deleting for good makes room."""
    application = apps.create(data_directory, limit_bytes=len(_FIRST))
    with testclient.TestClient(
        application, base_url="http://localhost"
    ) as client:
        template = _add(client)
        _delete(client, template.id)

        refused = stores.upload(client, _SECOND)

        assert refused.status_code == 503
        assert refused.json() == {
            "code": "library_full",
            "message": (
                "The library is full. Open the recycle bin and delete"
                " templates for good, then try again. If it is empty, first"
                " delete templates that nobody needs."
            ),
        }
        assert stores.upload(client, _FIRST).status_code == 200
        assert _delete_for_good(client, template.id).status_code == 204
        assert stores.upload(client, _SECOND).status_code == 201


def test_logs_no_name_and_no_id(
    client: testclient.TestClient,
    data_directory: pathlib.Path,
    clock: bins.Clock,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Checks every operation, an unreadable row and a removal by time."""
    caplog.set_level(logging.DEBUG, logger="uvicorn.error")
    kept = _add(client, _FIRST, "Secret-kept")
    doomed = _add(client, _SECOND, "Secret-doomed")
    unreadable = _add(client, _THIRD, "Secret-unreadable")
    for template in (kept, doomed, unreadable):
        _delete(client, template.id)
    assert _restore(client, kept.id).status_code == 200
    _delete(client, kept.id)
    stores.query(
        data_directory,
        "UPDATE templates SET deleted_at = 'Secret-time' WHERE id = ?",
        str(unreadable.id),
    )
    assert [entry.id for entry in _bin(client)] == [doomed.id, kept.id] or [
        entry.id for entry in _bin(client)
    ] == [kept.id, doomed.id]
    assert _delete_for_good(client, doomed.id).status_code == 204
    count = bins.day_count(data_directory, clock)
    for _ in range(31):
        clock.pass_days(1)
        count.run()

    assert not _bin(client)
    assert "cannot be read" in caplog.text
    ours = [
        record.getMessage()
        for record in caplog.records
        if record.name == "uvicorn.error"
    ]
    for private in (
        "Secret",
        str(kept.id),
        str(doomed.id),
        str(unreadable.id),
    ):
        assert not [line for line in ours if private in line]


@pytest.mark.parametrize("action", ["move", "restore", "delete for good"])
def test_a_full_disk_changes_nothing(
    client: testclient.TestClient,
    data_directory: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    action: str,
) -> None:
    """Checks the answer while the database cannot be written."""
    template = _add(client)
    if action != "move":
        _delete(client, template.id)
    before = (_names(client), _bin(client))
    acts: dict[str, _Action] = {
        "move": lambda of, identifier: of.delete(
            f"/api/templates/{identifier}"
        ),
        "restore": _restore,
        "delete for good": _delete_for_good,
    }

    with monkeypatch.context() as patch:
        stores.refuse_to_save(patch)
        response = acts[action](client, template.id)

    assert _code(response) == (503, "disk_full")
    assert (_names(client), _bin(client)) == before
    assert stores.file_path(data_directory, template.sha256).exists()


def test_restoring_at_once_brings_back_one_template(
    client: testclient.TestClient,
) -> None:
    """Checks that everyone who restores gets the same answer."""
    template = _add(client)
    _add(client, _SECOND, "Other")
    for _ in range(10):
        _delete(client, template.id)
        with futures.ThreadPoolExecutor(8) as pool:
            responses = list(
                pool.map(lambda _: _restore(client, template.id), range(8))
            )

        assert {response.status_code for response in responses} == {200}
        assert _names(client) == ["Invoice", "Other"]


def test_restoring_and_deleting_for_good_at_once(
    client: testclient.TestClient, data_directory: pathlib.Path
) -> None:
    """Checks that the template is wholly there or wholly gone."""
    store = stores.store(data_directory)
    outcomes: set[bool] = set()
    for number in range(30):
        content = f"field{number}".encode()
        template = store.add(stores.template(content, f"T{number}"), content)
        _delete(client, template.id)
        actions: list[_Action] = [_restore, _delete_for_good]
        if number % 2:
            actions.reverse()
        with futures.ThreadPoolExecutor(2) as pool:
            running = [
                pool.submit(action, client, template.id) for action in actions
            ]
            responses = [each.result() for each in running]

        codes = sorted(response.status_code for response in responses)
        restored = client.get(f"/api/templates/{template.id}").status_code
        # One of the two wins, and the other is told that it is not there.
        assert codes == ([200, 404] if restored == 200 else [204, 404])
        outcomes.add(restored == 200)
        assert not stores.templates_without_their_file(data_directory)
        assert not stores.leftovers(data_directory)


def test_uploading_while_deleting_for_good_at_once(
    client: testclient.TestClient, data_directory: pathlib.Path
) -> None:
    """Checks that every upload finds or makes a whole template."""
    done = threading.Event()
    store = stores.store(data_directory)

    def empty_until_done() -> int:
        removed = 0
        while not done.is_set():
            for summary in store.summaries():
                removed += bins.remove(store, summary.id)
            for entry in bins.of(store).entries():
                with contextlib.suppress(errors.RefusedError):
                    bins.of(store).delete_for_good(entry.id)
        return removed

    with futures.ThreadPoolExecutor(9) as pool:
        emptying = pool.submit(empty_until_done)
        try:
            responses = list(
                pool.map(lambda _: stores.upload(client), range(60))
            )
        finally:
            done.set()

    assert emptying.result() > 0
    assert {response.status_code for response in responses} <= {200, 201}
    assert not stores.templates_without_their_file(data_directory)
    assert not stores.leftovers(data_directory)


def test_a_name_taken_while_restoring_gets_a_number(
    data_directory: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks that no upload comes between the look and the restore."""
    store = stores.store(data_directory)
    store.prepare()
    old = store.add(stores.template(_FIRST, "Invoice"), _FIRST)
    bins.of(store).move(old.id)
    other = stores.template(_SECOND, "Invoice")
    uploading = threading.Thread(target=store.add, args=(other, _SECOND))
    real = template_names.free

    def meanwhile(name: str, is_taken: Callable[[str], bool]) -> str:
        monkeypatch.setattr(template_names, "free", real)
        uploading.start()
        uploading.join(timeout=0.2)
        assert uploading.is_alive()
        return real(name, is_taken)

    monkeypatch.setattr(template_names, "free", meanwhile)

    restored = bins.of(store).restore(old.id)

    uploading.join()
    assert restored.name == "Invoice"
    assert sorted(summary.name for summary in store.summaries()) == [
        "Invoice",
        "Invoice (2)",
    ]


def test_a_damaged_time_leaves_out_only_its_own_template(
    client: testclient.TestClient,
    data_directory: pathlib.Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Checks a time without a zone, which the app never writes."""
    damaged = _add(client)
    whole = _add(client, _SECOND, "Other")
    _delete(client, damaged.id)
    _delete(client, whole.id)
    stores.query(
        data_directory,
        "UPDATE templates SET deleted_at = '2026-12-01T12:00:00' WHERE id = ?",
        str(damaged.id),
    )

    assert [entry.id for entry in _bin(client)] == [whole.id]
    assert "cannot be read" in caplog.text
    assert str(damaged.id) not in caplog.text
    assert _restore(client, damaged.id).status_code == 200


def test_deleted_at_is_in_utc(
    data_directory: pathlib.Path, clock: bins.Clock
) -> None:
    """Checks a clock that gives another zone."""
    clock.time = datetime.datetime(
        2026, 12, 1, 1, tzinfo=datetime.timezone(datetime.timedelta(hours=8))
    )
    store = stores.store(data_directory)
    store.prepare()
    template = store.add(stores.template(_FIRST), _FIRST)

    bins.of(store, clock).move(template.id)

    row = stores.query(
        data_directory, "SELECT deleted_at, bin_day_counted FROM templates"
    )
    assert row == [("2026-11-30T17:00:00.000000+00:00", "2026-11-30")]
