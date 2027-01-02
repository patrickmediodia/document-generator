"""Check that CI requires both unit suites and their coverage reports."""

import pathlib
import subprocess

import pytest
import yaml

_ROOT = pathlib.Path(__file__).resolve().parents[3]
_WORKFLOW = _ROOT / ".github/workflows/ci.yml"
_RESULTS = ("success", "failure", "cancelled", "skipped", "timed_out", "")
_PARTS = ("page", "backend1", "backend2")
_PASSED = {
    "PAGE": "success",
    "BACKEND1": "success",
    "BACKEND2": "success",
    "PAGE_ID": "1",
    "BACKEND1_ID": "2",
    "BACKEND2_ID": "3",
}


def _gate(env: dict[str, str]) -> int:
    gate = yaml.safe_load(_WORKFLOW.read_text())["jobs"]["unit"]["steps"][1]
    return subprocess.run(
        ["bash", "-ec", gate["run"]], cwd=_ROOT, env=env, check=False
    ).returncode


@pytest.mark.parametrize("page", _RESULTS)
@pytest.mark.parametrize("first", _RESULTS)
@pytest.mark.parametrize("second", _RESULTS)
def test_required_job(page: str, first: str, second: str) -> None:
    """Run the actual gate for every combination of job results."""
    job = yaml.safe_load(_WORKFLOW.read_text())["jobs"]["unit"]
    assert job["name"] == "Tests / unit"
    assert job.get("needs") == list(_PARTS)
    assert job["if"] == "always()"
    assert job["timeout-minutes"] == 3
    assert "continue-on-error" not in job
    assert job["steps"][1]["env"] == {
        **{part.upper(): f"${{{{ needs.{part}.result }}}}" for part in _PARTS},
        **{
            f"{part.upper()}_ID": f"${{{{ needs.{part}.outputs.report }}}}"
            for part in _PARTS
        },
    }
    status = _gate(
        {**_PASSED, "PAGE": page, "BACKEND1": first, "BACKEND2": second}
    )
    assert (status == 0) == (page == first == second == "success")


@pytest.mark.parametrize("part", _PARTS)
def test_independent_suites(part: str) -> None:
    """Each job must pass and publish a report before the combined check."""
    job = yaml.safe_load(_WORKFLOW.read_text())["jobs"][part]
    assert job["timeout-minutes"] == 10
    assert not {"needs", "if", "continue-on-error"}.intersection(job)
    assert job["outputs"] == {
        "report": "${{ steps.upload.outputs.artifact-id }}"
    }
    *setup, tests, upload = job["steps"]
    assert {"working-directory": "frontend", "run": "npm ci"} in setup
    assert upload["id"] == "upload"
    assert upload["uses"].startswith("actions/upload-artifact@")
    name, command, path = "page", "page", "coverage/page"
    if part != "page":
        shard = part.removeprefix("backend")
        assert job["name"] == f"Tests / backend {shard}"
        assert job["env"]["SHARD"] == shard
        assert job["services"]["postgres"]["image"].startswith("postgres:16@")
        assert job["env"]["DOCGEN_TEST_POSTGRES_URL"] == (
            "postgresql+psycopg://postgres:postgres@localhost:5432/postgres"
        )
        name, path = "backend-${{ env.SHARD }}", "coverage/backend"
        command = 'backend "$SHARD/2"'
    assert tests == {"run": f"./scripts/test-unit.sh {command}"}
    hidden = {} if part == "page" else {"include-hidden-files": True}
    assert upload["with"] == {
        "name": f"coverage-{name}-" + "${{ github.run_attempt }}",
        "path": path,
        "retention-days": 7,
        "if-no-files-found": "error",
        **hidden,
    }


def test_report_flow() -> None:
    """Check the shards, combine them, summarize, then publish."""
    jobs = yaml.safe_load(_WORKFLOW.read_text())["jobs"]
    steps = jobs["unit"]["steps"]
    for name in (*_PARTS, "unit"):
        for step in jobs[name]["steps"]:
            assert "continue-on-error" not in step and "if" not in step
    checkout, _, *downloads, check, uv, sync, combine = steps[:9]
    summary, upload, receipt = steps[9:]
    assert checkout["uses"].startswith("actions/checkout@")
    folders = ("coverage/page", "shards/1", "shards/2")
    for part, folder, download in zip(_PARTS, folders, downloads, strict=True):
        assert download["uses"].startswith("actions/download-artifact@")
        assert download["with"] == {
            "artifact-ids": "${{ needs." + part + ".outputs.report }}",
            "path": folder,
            "merge-multiple": True,
        }
    assert check == {
        "run": "python3 scripts/ci/check_unit_shards.py shards/1 shards/2"
    }
    assert uv["uses"].startswith("astral-sh/setup-uv@")
    assert sync == {"working-directory": "backend", "run": "uv sync --locked"}
    assert combine == {"run": "./scripts/ci/combine-coverage.sh shards"}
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


@pytest.mark.parametrize("side", ["PAGE_ID", "BACKEND1_ID", "BACKEND2_ID"])
@pytest.mark.parametrize("invalid", ["", "0", "1,2", "123\n", "same"])
def test_invalid_ids(side: str, invalid: str) -> None:
    """Empty or ambiguous IDs must stop the job before any download."""
    if invalid == "same":
        invalid = _PASSED["BACKEND1_ID" if side == "PAGE_ID" else "PAGE_ID"]
    assert _gate({**_PASSED, side: invalid}) != 0


def test_backend_jobs_with_one_report() -> None:
    """Two backend jobs cannot have uploaded the same report."""
    assert _gate({**_PASSED, "BACKEND2_ID": _PASSED["BACKEND1_ID"]}) != 0
