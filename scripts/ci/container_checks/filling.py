"""Checks that a template can be filled, which a process of its own does."""

import io
import json
import zipfile

from container_checks import api
from container_checks import documents
from container_checks import failures
from container_checks import stack


def fills_a_template(app: stack.Stack) -> None:
    """Uploads a template, fills it, and reads the answer in the document."""
    app.start()
    content = documents.letter("Dear {{reader}}")
    identifier = api.upload(app.port, "Filled.docx", content)
    answer = "Marmalade"
    status, body = api.exchange(
        app.port,
        "POST",
        f"/api/templates/{identifier}/documents",
        json.dumps({"answers": {"reader": answer}}).encode(),
        "application/json",
    )
    failures.require(status == 200, f"filling answered {status}: {body[:200]}")
    with zipfile.ZipFile(io.BytesIO(body)) as package:
        text = package.read("word/document.xml").decode()
    failures.require(answer in text, "the document lacks the answer")
    failures.report("AC-007", "a template is filled under the checks' limits")
