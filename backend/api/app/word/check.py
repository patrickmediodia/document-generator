"""Checks one document in a process of its own, under limits.

Run as `python -m app.word.check`, with the file on standard input. One JSON
object comes out: an Accepted or a Refused.
"""

from collections.abc import Callable

from app import errors
from app.word import refusals
from app.word import results
from app.word import sample
from app.word.fields import fields
from app.word.fields import left_reading
from app.word.isolation import isolated
from app.word.package import packages
from app.word.values import date_styles

# Ends a check that nobody waits for any more.
ALARM_SECONDS = 14


def examine(content: bytes) -> results.Result:
    """Checks a document and finds its fields.

    Args:
        content: The file.

    Returns:
        The fields and notices, or why the file cannot be used.
    """
    try:
        left = left_reading.Reading()
        roots = packages.open_package(content, left)
        language = date_styles.document_language(content)
        scan = fields.scan(roots, language, left)
    except errors.RefusedError as refused:
        return results.refused(refused.code, refused.message)
    except MemoryError:
        return results.refused(*refusals.TOO_LARGE)
    return results.Accepted(
        fields=scan.fields,
        notices=scan.notices,
        place_counts=scan.place_counts,
        dates=scan.dates,
        differing_titles=scan.differing_titles,
    )


def main(
    examine_content: Callable[[bytes], results.Result] = examine,
    seconds: int = ALARM_SECONDS,
) -> None:
    """Checks the file on standard input in a limited process.

    Args:
        examine_content: Checks the file under the limits.
        seconds: When the process ends, whatever it is doing.
    """
    isolated.run(
        lambda content: examine_content(content).model_dump_json().encode(),
        lambda: isinstance(examine(sample.build()), results.Accepted),
        results.refused(*refusals.TOO_LARGE).model_dump_json().encode(),
        seconds,
    )


if __name__ == "__main__":
    main()
