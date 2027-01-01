"""Checks reuse of isolated document inspections."""

import asyncio
import collections
import hashlib
import pathlib
from unittest import mock
import uuid

import apps
import documents
from fastapi import testclient
import filled
import pytest
import stores

from app import api_models
from app import errors
from app.processing import checking
from app.processing import inspections
from app.processing import limited_process
from app.word import date_starts
from app.word.filling import prepare

DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
_LETTER = documents.docx(
    documents.paragraph("{{name}}") * 501
    + "<w:p>"
    + documents.control(documents.DATE, tag="day")
    + "</w:p><w:p>"
    + documents.control(documents.TEXT, tag="saved")
    + "</w:p>"
)


def _upload(client: testclient.TestClient) -> api_models.Template:
    response = client.post(
        "/api/templates?filename=letter.docx",
        content=_LETTER,
        headers={"content-type": DOCX},
    )
    assert response.status_code == 201, response.text
    return api_models.Template.model_validate_json(response.content)


def test_reuses_the_upload_inspection(client: testclient.TestClient) -> None:
    """Checks that only replacement runs again, even with different answers."""
    with mock.patch.object(
        limited_process, "run", wraps=limited_process.run
    ) as run:
        template = _upload(client)
        path = f"/api/templates/{template.id}/documents"
        for name in ("Ann", "Lee"):
            response = client.post(
                path, json={"format": "word", "answers": {"name:name": name}}
            )
            assert response.status_code == 200, response.text
            assert filled.paragraphs(filled.part(response.content)) == [
                *([name] * 501),
                "",
                "",
            ]
        assert [call.args[0] for call in run.call_args_list] == [
            checking.CHECK_COMMAND,
            checking.FILL_COMMAND,
            checking.FILL_COMMAND,
        ]


def _exercise(
    client: testclient.TestClient, template: api_models.Template
) -> list[bytes]:
    path = f"/api/templates/{template.id}/documents"
    saved = {"name:day": "2026-04-04", "name:saved": "shown"}
    response = client.post(path, json={"format": "word", "answers": saved})
    assert response.status_code == 200, response.text
    assert filled.paragraphs(filled.part(response.content))[-2:] == [
        "4 April 2026",
        "shown",
    ]
    outputs = [response.content]
    for answers, status in [
        ({"name:day": "2026-02-30"}, 422),
        ({"name:name": "x" * 10_000}, 413),
    ]:
        refusal = client.post(path, json={"format": "word", "answers": answers})
        assert refusal.status_code == status
        outputs.append(refusal.content)
    return outputs


def test_refills_after_restart(data_directory: pathlib.Path) -> None:
    """Compares saved values, dates and refusals after a cache miss."""
    with testclient.TestClient(
        apps.create(data_directory), base_url="http://localhost"
    ) as client:
        template = _upload(client)
        warm = _exercise(client, template)
    with (
        testclient.TestClient(
            apps.create(data_directory), base_url="http://localhost"
        ) as client,
        mock.patch.object(
            limited_process, "run", wraps=limited_process.run
        ) as run,
    ):
        assert _exercise(client, template) == warm
        assert [call.args[0] for call in run.call_args_list] == [
            checking.CHECK_COMMAND,
            checking.FILL_COMMAND,
        ]


@pytest.mark.parametrize("fault", ["record", "version", "bounds"])
def test_checks_again_when_metadata_is_untrusted(fault: str) -> None:
    """Rejects even a well-formed change to the repetition count."""
    records: collections.OrderedDict[bytes, bytes] = collections.OrderedDict()
    with mock.patch.object(collections, "OrderedDict", return_value=records):
        programs = checking.DocumentPrograms()
    source = checking.Source(uuid.uuid4(), _LETTER)
    original = asyncio.run(programs.find_fields(source))
    with (
        mock.patch.object(
            limited_process, "run", wraps=limited_process.run
        ) as run,
        pytest.MonkeyPatch.context() as patch,
    ):
        if fault == "record":
            key, data = next(iter(records.items()))
            records[key] = data.replace(b'"name:name":501', b'"name:name":101')
            assert records[key] != data
        elif fault == "version":
            patch.setattr(inspections, "REVISION", b"new")
        else:
            patch.setattr(checking, "MAX_RESULT_BYTES", 1)
        if fault == "bounds":
            with pytest.raises(errors.RefusedError):
                asyncio.run(programs.find_fields(source))
        else:
            assert asyncio.run(programs.find_fields(source)) == original
        assert [call.args[0] for call in run.call_args_list] == [
            checking.CHECK_COMMAND
        ]


def test_evicts_the_least_recently_used(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Fits two records with their index, even after replacing one."""
    monkeypatch.setattr(inspections, "CAPACITY_BYTES", 2048)
    cache = inspections.Cache()
    sha256 = hashlib.sha256(_LETTER).hexdigest()
    scan = asyncio.run(checking.DocumentPrograms().check(_LETTER))
    first, second, third = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    for identifier in (first, second, second):
        cache.remember(identifier, sha256, scan, checking.MAX_RESULT_BYTES)
    assert cache.lookup(first, sha256, checking.MAX_RESULT_BYTES) == scan
    cache.remember(third, sha256, scan, checking.MAX_RESULT_BYTES)
    assert cache.lookup(second, sha256, checking.MAX_RESULT_BYTES) is None
    assert cache.lookup(first, sha256, checking.MAX_RESULT_BYTES) == scan
    assert cache.lookup(third, sha256, checking.MAX_RESULT_BYTES) == scan


def test_verifies_the_file_on_a_hit(
    client: testclient.TestClient, data_directory: pathlib.Path
) -> None:
    """Checks a changed byte without changing the size."""
    template = _upload(client)
    path = stores.file_path(data_directory, template.sha256)
    path.write_bytes(b"X" + _LETTER[1:])
    with mock.patch.object(
        limited_process, "run", wraps=limited_process.run
    ) as run:
        response = client.post(
            f"/api/templates/{template.id}/documents",
            json={"format": "word", "answers": {}},
        )
        assert response.status_code == 500
        assert b"template_file_damaged" in response.content
        run.assert_not_called()


def test_reuses_notices_and_pdf_input() -> None:
    """Checks that no mutable result or saved answer changes a blank file."""
    programs = checking.DocumentPrograms()
    source = checking.Source(uuid.uuid4(), _LETTER)
    cold = asyncio.run(programs.find_fields(source))
    settled = date_starts.settle(cold).model_copy(deep=True)
    assert settled.notices
    blank = prepare.make(cold, {}, for_pdf=True)
    package = asyncio.run(programs.fill(_LETTER, blank))
    cold.place_counts.clear()
    warm = asyncio.run(programs.find_fields(source))
    assert date_starts.settle(warm) == settled
    assert warm.place_counts["name:name"] == 501
    written = prepare.make(warm, {}, for_pdf=True)
    assert asyncio.run(programs.fill(_LETTER, written)) == package
    assert "shown" not in filled.paragraphs(filled.part(package))


def test_keys_by_both_source_and_template() -> None:
    """Rechecks a changed source or identifier independently."""
    programs = checking.DocumentPrograms()
    source = checking.Source(uuid.uuid4(), _LETTER)
    other = documents.docx(documents.paragraph("{{other}}"))
    with mock.patch.object(
        limited_process, "run", wraps=limited_process.run
    ) as run:
        original = asyncio.run(programs.find_fields(source))
        second = checking.Source(uuid.uuid4(), _LETTER)
        assert asyncio.run(programs.find_fields(second)) == original
        changed = checking.Source(source.identifier, other)
        assert asyncio.run(programs.find_fields(changed)) != original
        assert run.call_count == 3
