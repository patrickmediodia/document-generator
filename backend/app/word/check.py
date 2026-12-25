"""Checks one document in a process of its own, under limits.

Run as `python -m app.word.check`, with the file on standard input. One JSON
object comes out: an Accepted or a Refused.

The process warms up before it limits itself, because Python and its
libraries open files the first time they need some of their parts.
"""

from collections.abc import Callable
import signal
import sys

from app import errors
from app.word import date_styles
from app.word import fields
from app.word import limits
from app.word import packages
from app.word import refusals
from app.word import results
from app.word import sample

# Ends a check that nobody waits for any more.
ALARM_SECONDS = 14
SETUP_FAILED_EXIT = 3


def examine(content: bytes) -> results.Result:
    """Checks a document and finds its fields.

    Args:
        content: The file.

    Returns:
        The fields and notices, or why the file cannot be used.
    """
    try:
        roots = packages.open_package(content)
        scan = fields.scan(roots, date_styles.document_language(content))
    except errors.RefusedError as refused:
        return results.refused(refused.code, refused.message)
    except MemoryError:
        return results.refused(*refusals.TOO_LARGE)
    return results.Accepted(
        fields=scan.fields,
        notices=scan.notices,
        places=scan.places,
        dates=scan.dates,
    )


def main(
    examine_content: Callable[[bytes], results.Result] = examine,
    seconds: int = ALARM_SECONDS,
) -> None:
    """Reads a file, limits the process, checks the file and writes the result.

    Args:
        examine_content: Checks the file under the limits.
        seconds: When the process ends, whatever it is doing.
    """
    if sys.platform != "win32":
        signal.alarm(seconds)
    content = sys.stdin.buffer.read()
    if not isinstance(examine(sample.build()), results.Accepted):
        sys.exit(SETUP_FAILED_EXIT)
    # Made while there is memory to make it with.
    too_large = results.refused(*refusals.TOO_LARGE).model_dump_json()
    try:
        limits.restrict()
    except OSError, ValueError:
        sys.exit(SETUP_FAILED_EXIT)
    try:
        output = examine_content(content).model_dump_json()
    except MemoryError:
        output = too_large
    sys.stdout.buffer.write(output.encode())


if __name__ == "__main__":
    main()
