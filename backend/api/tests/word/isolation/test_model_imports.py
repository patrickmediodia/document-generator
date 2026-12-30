"""Check the model imports of each Word child through its whole request."""

import pathlib
import subprocess
import sys

import documents
import pytest

from app.word import fill
from app.word import results
from app.word import sample


@pytest.mark.parametrize("program", ["check", "fill"])
@pytest.mark.parametrize("case", ["success", "refusal"])
def test_word_child_avoids_full_api(program: str, case: str) -> None:
    """Neither starting nor processing a file needs the full API models."""
    probe = """
import importlib
import sys

child = importlib.import_module("app.word." + sys.argv[1])
loaded = "app.api_models" in sys.modules
child.main()
if loaded or "app.api_models" in sys.modules:
    sys.exit(1)
"""
    content = sample.build()
    if case == "refusal":
        content = documents.docx(parts={"word/document.xml": "<broken"})
    if program == "fill":
        header, _, _ = fill.sample_request().partition(b"\n")
        content = header + b"\n" + content
    reply = subprocess.run(
        [sys.executable, "-B", "-c", probe, program],
        cwd=pathlib.Path(__file__).resolve().parents[3],
        env={},
        input=content,
        capture_output=True,
        timeout=30,
        check=False,
    )
    if case == "refusal":
        results.Refused.model_validate_json(reply.stdout)
    elif program == "check":
        results.Accepted.model_validate_json(reply.stdout)
    else:
        assert reply.stdout.startswith(b"PK")
    assert reply.returncode == 0, "Use shared models in the Word child"
