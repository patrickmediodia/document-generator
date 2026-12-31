"""Checks that a template can be filled, which a process of its own does."""

import io
import json
import zipfile

from container_checks import api
from container_checks import documents
from container_checks import failures
from container_checks import stack


def _only_field(app: stack.Stack, identifier: str) -> str:
    """Reads the ID of a template's one field.

    Returns:
        The ID.

    Raises:
        failures.CheckError: The template has no such field.
    """
    body = api.request(app.port, "GET", f"/api/templates/{identifier}")[1]
    match json.loads(body):
        case {"fields": [{"id": str(field)}]}:
            return field
    raise failures.CheckError(f"the template has no one field: {body[:200]}")


def fills_a_template(app: stack.Stack) -> None:
    """Uploads a template, fills it, and reads the answer in the document."""
    app.start()
    content = documents.letter("Dear {{reader}}")
    identifier = api.upload(app.port, "Filled.docx", content)
    answer = "Marmalade"
    answers = {
        "format": "word",
        "answers": {_only_field(app, identifier): answer},
    }
    status, body = api.exchange(
        app.port,
        "POST",
        f"/api/templates/{identifier}/documents",
        json.dumps(answers).encode(),
        "application/json",
    )
    failures.require(
        status == 200, f"filling answered {status}: {body[:200]!r}"
    )
    with zipfile.ZipFile(io.BytesIO(body)) as package:
        text = package.read("word/document.xml").decode()
    failures.require(answer in text, "the document lacks the answer")
    failures.report("AC-007", "a template is filled under the checks' limits")
