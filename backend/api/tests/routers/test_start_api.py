"""Tests starts over HTTP, and records stored without them."""

import json
import pathlib

import documents
import filled
import start_documents as built
import stores

_SOURCE = documents.docx(
    built.text(built.run("Acme"))
    + built.date("15 September 2026", "2026-09-15", tag="day")
    + built.choice("Blue", tag="colour")
)


def test_upload_answers_each_start_and_a_saved_copy_keeps_the_text(
    tmp_path: pathlib.Path,
) -> None:
    """Checks the upload's answer and a document made from the starts."""
    with stores.client(tmp_path) as client:
        template = stores.upload(client, _SOURCE).json()
        starts = {field["id"]: field["start"] for field in template["fields"]}
        identifier = template["id"]
        made = client.post(
            f"/api/templates/{identifier}/documents",
            json={"format": "word", "answers": starts},
        )

    assert starts == {
        "name:a": "Acme",
        "name:day": "2026-09-15",
        "name:colour": "",
    }
    assert [notice["code"] for notice in template["notices"]] == [
        "starts_empty"
    ]
    assert made.status_code == 200, made.text
    assert filled.paragraphs(filled.part(made.content))[0] == "Acme"


def test_a_template_stored_without_starts_or_ticks_opens(
    tmp_path: pathlib.Path,
) -> None:
    """Checks a record that has only what every version stored."""
    source = documents.docx(
        built.text(built.run("Acme"))
        + "<w:p>"
        + documents.control(documents.CHECKBOX, tag="box")
        + "</w:p>"
    )
    with stores.client(tmp_path) as client:
        template = stores.upload(client, source).json()
        for field in template["fields"]:
            field.pop("start", None)
            field.pop("checked", None)
            field.pop("differs", None)
        stores.query(
            tmp_path,
            "UPDATE versions SET fields = ?",
            json.dumps(template["fields"]),
        )

        identifier = template["id"]
        answer = client.get(f"/api/templates/{identifier}")

    assert answer.status_code == 200, answer.text
    fields = answer.json()["fields"]
    assert fields[0]["start"] == ""
    assert fields[1]["checked"] is False
    assert fields[1]["differs"] is False
