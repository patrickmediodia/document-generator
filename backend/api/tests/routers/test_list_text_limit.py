"""Tests how much text the lists of an uploaded document may hold together."""

import pathlib

import documents
import pytest
import stores

from app.word.fields import list_text

_LIMIT = 1_000_000


def _list(tag: str, length: int) -> str:
    """Builds a list of one option, whose label and value have a total length.

    Returns:
        A paragraph with the list.
    """
    listed = documents.choices("dropDownList", ("o" * (length - 1), "1"))
    return f"<w:p>{documents.control(listed, tag=tag)}</w:p>"


def test_accepts_lists_at_the_limit(tmp_path: pathlib.Path) -> None:
    """Checks exactly as much text as a template may hold."""
    source = documents.docx(
        _list("a", _LIMIT // 2) + _list("b", _LIMIT - _LIMIT // 2)
    )

    with stores.client(tmp_path) as client:
        response = stores.upload(client, source)

    assert response.status_code == 201, response.text


def test_refuses_lists_over_the_limit(tmp_path: pathlib.Path) -> None:
    """Checks one character too many, over two lists."""
    source = documents.docx(
        _list("a", _LIMIT // 2) + _list("b", _LIMIT - _LIMIT // 2 + 1)
    )

    with stores.client(tmp_path) as client:
        response = stores.upload(client, source)
        listed = client.get("/api/templates").json()

    assert response.status_code == 422
    assert response.json()["code"] == "contents_too_large"
    assert "1,000,000 characters" in response.json()["message"]
    assert "Shorten" in response.json()["message"]
    assert listed == {"templates": []}


def test_a_stored_template_over_the_limit_opens_and_fills(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks a template that was stored before there was a limit."""
    source = documents.docx(_list("a", _LIMIT + 1))

    with stores.client(tmp_path) as client:
        with monkeypatch.context() as before:
            before.setattr(list_text, "MAX_LENGTH", 2 * _LIMIT)
            identifier = stores.upload(client, source).json()["id"]
        opened = client.get(f"/api/templates/{identifier}")
        made = client.post(
            f"/api/templates/{identifier}/documents",
            json={"format": "word", "answers": {}},
        )

    assert opened.status_code == 200, opened.text
    assert made.status_code == 200, made.text
