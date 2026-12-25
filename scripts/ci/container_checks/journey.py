"""Runs the main browser journey against the container."""

import os
import subprocess

from container_checks import api
from container_checks import failures
from container_checks import stack


def run(app: stack.Stack) -> None:
    """Runs the journey in Chromium, which empties the test library."""
    app.start()
    frontend = app.source / "frontend"
    result = subprocess.run(
        [
            "./node_modules/.bin/playwright",
            "test",
            "journey",
            "--project=chromium",
        ],
        cwd=frontend,
        env={**os.environ, "DOCGEN_TEST_URL": f"http://{api.HOST}:{app.port}"},
        check=False,
    )
    failures.require(result.returncode == 0, "the journey failed")
    failures.report("AC-013", "the main journey works in the container")
