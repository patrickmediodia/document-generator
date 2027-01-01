"""Check that CI requires both unit suites and their coverage reports."""

import pathlib
import subprocess

import pytest
import yaml

_ROOT = pathlib.Path(__file__).resolve().parents[3]
_WORKFLOW = _ROOT / ".github/workflows/ci.yml"
_RESULTS = ("success", "failure", "cancelled", "skipped", "timed_out", "")


@pytest.mark.parametrize("page", _RESULTS)
@pytest.mark.parametrize("backend", _RESULTS)
def test_required_job(page: str, backend: str) -> None:
    """Run the actual gate for every pair of job results."""
    job = yaml.safe_load(_WORKFLOW.read_text())["jobs"]["unit"]
    assert job["name"] == "Tests / unit"
    assert job.get("needs") == ["page", "backend"]
    assert job["if"] == "always()"
    assert job["timeout-minutes"] == 3
    assert "continue-on-error" not in job
    gate = job["steps"][1]
    assert gate["env"] == {
        "PAGE": "${{ needs.page.result }}",
        "BACKEND": "${{ needs.backend.result }}",
        "PAGE_ID": "${{ needs.page.outputs.report }}",
        "BACKEND_ID": "${{ needs.backend.outputs.report }}",
    }
    result = subprocess.run(
        ["bash", "-ec", gate["run"]],
        cwd=_ROOT,
        env={
            "PAGE": page,
            "BACKEND": backend,
            "PAGE_ID": "1",
            "BACKEND_ID": "2",
        },
        check=False,
    )
    assert (result.returncode == 0) == (page == backend == "success")


@pytest.mark.parametrize("part", ["page", "backend"])
def test_independent_suites(part: str) -> None:
    """Each suite must pass and publish a report before the combined check."""
    jobs = yaml.safe_load(_WORKFLOW.read_text())["jobs"]
    assert part in jobs
    job = jobs[part]
    assert job["timeout-minutes"] == 10
    assert not {"needs", "if", "continue-on-error"}.intersection(job)
    assert job["outputs"] == {
        "report": "${{ steps.upload.outputs.artifact-id }}"
    }
    *setup, tests, upload = job["steps"]
    assert {"working-directory": "frontend", "run": "npm ci"} in setup
    assert tests == {"run": f"./scripts/test-unit.sh {part}"}
    assert upload["id"] == "upload"
    assert upload["uses"].startswith("actions/upload-artifact@")
    assert upload["with"] == {
        "name": f"coverage-{part}-" + "${{ github.run_attempt }}",
        "path": f"coverage/{part}",
        "retention-days": 7,
        "if-no-files-found": "error",
    }
    if part == "backend":
        assert job["services"]["postgres"]["image"].startswith("postgres:16@")
        assert job["env"]["DOCGEN_TEST_POSTGRES_URL"] == (
            "postgresql+psycopg://postgres:postgres@localhost:5432/postgres"
        )


def test_report_flow() -> None:
    """Download only the reports that passed, summarize, then publish."""
    jobs = yaml.safe_load(_WORKFLOW.read_text())["jobs"]
    steps = jobs["unit"]["steps"]
    for name in ("page", "backend", "unit"):
        for step in jobs[name]["steps"]:
            assert "continue-on-error" not in step and "if" not in step
    checkout, _, page, backend, summary, upload, receipt = steps
    assert checkout["uses"].startswith("actions/checkout@")
    for part, download in (("page", page), ("backend", backend)):
        assert download["uses"].startswith("actions/download-artifact@")
        assert download["with"] == {
            "artifact-ids": "${{ needs." + part + ".outputs.report }}",
            "path": f"coverage/{part}",
            "merge-multiple": True,
        }
    assert summary == {
        "run": "python3 scripts/ci/summarize_coverage.py coverage "
        '>>"${GITHUB_STEP_SUMMARY}"'
    }
    assert upload["id"] == "combined"
    assert upload["uses"].startswith("actions/upload-artifact@")
    assert upload["with"] == {
        "name": "coverage",
        "path": "coverage",
        "retention-days": 7,
        "if-no-files-found": "error",
        "overwrite": True,
    }
    assert receipt["env"] == {
        "REPORT": "${{ steps.combined.outputs.artifact-id }}"
    }
    for report in ("", "123"):
        result = subprocess.run(
            ["bash", "-ec", receipt["run"]], env={"REPORT": report}, check=False
        )
        assert (result.returncode == 0) == bool(report)


@pytest.mark.parametrize("side", ["PAGE_ID", "BACKEND_ID"])
@pytest.mark.parametrize("invalid", ["", "0", "1,2", "123\n", "same"])
def test_invalid_ids(side: str, invalid: str) -> None:
    """Empty or ambiguous IDs must stop the job before any download."""
    gate = yaml.safe_load(_WORKFLOW.read_text())["jobs"]["unit"]["steps"][1]
    result = subprocess.run(
        ["bash", "-ec", gate["run"]],
        cwd=_ROOT,
        env={
            "PAGE": "success",
            "BACKEND": "success",
            "PAGE_ID": "42",
            "BACKEND_ID": "42",
            side: "42" if invalid == "same" else invalid,
        },
        check=False,
    )
    assert result.returncode != 0
