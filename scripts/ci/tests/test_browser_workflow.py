"""Checks the browser jobs and runs their actual merge gate with bad results."""

import pathlib
import subprocess

import pytest
import yaml

_WORKFLOW = (
    pathlib.Path(__file__).resolve().parents[3] / ".github/workflows/ci.yml"
)


def test_two_independent_shards() -> None:
    """Run each half exactly once and keep diagnostics separate."""
    jobs = yaml.safe_load(_WORKFLOW.read_text())["jobs"]
    pull = {"run": "./scripts/ci/playwright.sh pull"}
    for number in ("1", "2"):
        job = jobs[f"browser{number}"]
        assert "needs" not in job and "continue-on-error" not in job
        assert job["env"]["SHARD"] == number
        assert job["env"]["PLAYWRIGHT_IN_DOCKER"] == "1"
        steps = job["steps"]
        assert steps.index(pull) < steps.index(
            {"id": "discovery", "run": "./scripts/ci/check-browser-shards.sh"}
        )
        tests = [step for step in steps if step.get("id") == "browser-tests"]
        assert tests == [
            {
                "id": "browser-tests",
                "run": './scripts/test-browser.sh --shard="$SHARD/2"',
            }
        ]
        uploads = [
            step["with"]["name"]
            for step in steps
            if "with" in step and "name" in step["with"]
        ]
        assert uploads == [
            "browser-results-${{ env.SHARD }}",
            "new-screenshots",
        ]
    dex = jobs["sign-in"]
    assert dex["steps"][-2:] == [pull, {"run": "./scripts/test-sign-in.sh"}]
    assert "needs" not in dex
    assert dex["env"]["PLAYWRIGHT_IN_DOCKER"] == "1"
    assert not any("upload-artifact" in s.get("uses", "") for s in dex["steps"])


@pytest.mark.parametrize("side", ["FIRST", "SECOND"])
@pytest.mark.parametrize(
    "result", ["success", "failure", "skipped", "cancelled", "timed_out", ""]
)
def test_gate_requires_both_successes(side: str, result: str) -> None:
    """Even a skipped or missing dependency must fail the required job."""
    job = yaml.safe_load(_WORKFLOW.read_text())["jobs"]["browser"]
    assert job["name"] == "Tests / browser"
    assert job["needs"] == ["browser1", "browser2"]
    assert job["if"] == "always()"
    assert "continue-on-error" not in job
    (step,) = job["steps"]
    assert set(step) == {"name", "run", "env"}
    assert step["env"] == {
        "FIRST": "${{ needs.browser1.result }}",
        "SECOND": "${{ needs.browser2.result }}",
    }
    gate = subprocess.run(
        ["bash", "-ec", step["run"]],
        env={"FIRST": "success", "SECOND": "success", side: result},
        check=False,
    )
    assert (gate.returncode == 0) == (result == "success")
