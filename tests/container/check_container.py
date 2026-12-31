"""Builds the app's container and checks it as people run it.

It works on a Compose project of its own, never on the one that `compose.yaml`
names, and removes that project's container, image and data at the end.
"""

import os
import pathlib
import signal
import sys
import tempfile

from container_checks import backups
from container_checks import capacity
from container_checks import failures
from container_checks import filling
from container_checks import isolation
from container_checks import journey
from container_checks import memory
from container_checks import pdfs
from container_checks import privacy
from container_checks import stack
from container_checks import updates

ROOT = pathlib.Path(__file__).resolve().parents[2]


def _settings(scratch: pathlib.Path) -> stack.Stack:
    """Reads which project and port to test with.

    Returns:
        The test project, built from this checkout.
    """
    return stack.Stack(
        project=os.environ.get("DOCGEN_TEST_PROJECT")
        or "documents-generator-test",
        port=int(os.environ.get("DOCGEN_TEST_PORT") or "18080"),
        source=ROOT,
        scratch=scratch,
    )


def _check(app: stack.Stack, base: str) -> None:
    """Runs every check on one test project, in an order that shares starts.

    Args:
        app: The test project.
        base: The revision to update from.
    """
    pdfs.makes_a_pdf_on_a_first_start(app)
    with privacy.marked_files(app.source) as marker:
        updates.keeps_templates(app, base)
        isolation.check(app)
        privacy.image_has_no_local_files(app, marker)
    journey.run(app)
    filling.fills_a_template(app)
    pdfs.makes_a_pdf(app)
    updates.stop_waits_for_an_upload(app)
    backups.saves_and_restores(app)
    backups.starts_on_a_full_disk(app)
    backups.never_downloads(app)
    updates.refuses_newer_data(app)
    memory.checks_end_and_the_app_stays(app)
    privacy.logs_name_nothing(app)
    capacity.check(app)


def _interrupted(number: int, _: object) -> None:
    """Ends the run through its `finally` blocks, which remove the project."""
    sys.exit(128 + number)


def main() -> int:
    """Checks the container.

    Returns:
        Zero if every check passed, one otherwise.
    """
    for number in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(number, _interrupted)
    with tempfile.TemporaryDirectory(prefix="docgen-container-") as scratch:
        app = _settings(pathlib.Path(scratch))
        try:
            app.require_unused()
        except failures.CheckError as error:
            print(f"FAIL {error}", file=sys.stderr)
            return 1
        passed = False
        try:
            _check(app, os.environ.get("DOCGEN_BASE_REVISION") or "HEAD")
            passed = True
        except failures.CheckError as error:
            print(f"FAIL {error}", file=sys.stderr)
            return 1
        finally:
            # For every kind of failure, also one that the checks do not name.
            if not passed:
                app.show_logs()
            app.remove()
    print("Every container check passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
