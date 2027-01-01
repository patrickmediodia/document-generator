"""Checks the browser jobs and runs their merge gates with bad results."""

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


def test_each_sign_in_browser_runs_once() -> None:
    """The two jobs run the whole sign-in suite, a browser each."""
    jobs = yaml.safe_load(_WORKFLOW.read_text())["jobs"]
    pull = {"run": "./scripts/ci/playwright.sh pull"}
    tests = {"run": './scripts/test-sign-in.sh --project="$SIGN_IN_BROWSER"'}
    for browser in ("chromium", "firefox"):
        job = jobs[f"sign-in-{browser}"]
        assert "needs" not in job and "continue-on-error" not in job
        assert job["env"] == {
            "PLAYWRIGHT_IN_DOCKER": "1",
            "SIGN_IN_BROWSER": browser,
        }
        assert job["steps"][-2:] == [pull, tests]
        assert not any(
            "upload-artifact" in s.get("uses", "") for s in job["steps"]
        )


@pytest.mark.parametrize(
    ("name", "title", "needs", "variables"),
    [
        (
            "browser",
            "Tests / browser",
            ["browser1", "browser2"],
            ["FIRST", "SECOND"],
        ),
        (
            "sign-in",
            "Tests / sign-in with Dex",
            ["sign-in-chromium", "sign-in-firefox"],
            ["CHROMIUM", "FIREFOX"],
        ),
    ],
)
@pytest.mark.parametrize("side", [0, 1])
@pytest.mark.parametrize(
    "result", ["success", "failure", "skipped", "cancelled", "timed_out", ""]
)
def test_gate_requires_both_successes(
    name: str,
    title: str,
    needs: list[str],
    variables: list[str],
    side: int,
    result: str,
) -> None:
    """Even a skipped or missing dependency must fail the required job."""
    job = yaml.safe_load(_WORKFLOW.read_text())["jobs"][name]
    assert job["name"] == title
    assert job["needs"] == needs
    assert job["if"] == "always()"
    assert "continue-on-error" not in job
    (step,) = job["steps"]
    assert set(step) == {"name", "run", "env"}
    assert step["env"] == {
        variable: f"${{{{ needs.{job_id}.result }}}}"
        for variable, job_id in zip(variables, needs, strict=True)
    }
    gate = subprocess.run(
        ["bash", "-ec", step["run"]],
        env=dict.fromkeys(variables, "success") | {variables[side]: result},
        check=False,
    )
    assert (gate.returncode == 0) == (result == "success")
