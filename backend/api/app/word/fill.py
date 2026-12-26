"""Fills one document in a process of its own, under limits.

Run as `python -m app.word.fill`. Standard input holds the order as one line of
JSON, then the file. The filled package comes out, or a Refused as JSON.
"""

import gc

from app import errors
from app.word import refusals
from app.word import results
from app.word import sample
from app.word.fields import places
from app.word.filling import order
from app.word.filling import package
from app.word.isolation import isolated

# Ends a filling that nobody waits for any more.
ALARM_SECONDS = 14


def request(content: bytes, written: order.Order) -> bytes:
    """Puts together the input of this program.

    Returns:
        The order and the file.
    """
    return written.model_dump_json().encode() + b"\n" + content


def make(data: bytes) -> bytes:
    """Fills the file as the order says.

    Args:
        data: The input of this program.

    Returns:
        The filled package, or why there is none.
    """
    header, _, content = data.partition(b"\n")
    try:
        return package.fill(content, order.Order.model_validate_json(header))
    except errors.RefusedError as refused:
        answer = results.refused(refused.code, refused.message)
    except MemoryError:
        answer = results.refused(*refusals.TOO_LARGE)
    return answer.model_dump_json().encode()


def sample_request() -> bytes:
    """Builds an input that fills every kind of field of the sample.

    Returns:
        The order and the sample.
    """
    values: dict[str, str | bool] = {
        "name:text": "a\nb",
        "name:date": "2000-01-01",
        "name:choice": "a",
        "name:checkbox": True,
    }
    kinds = {
        "name:text": places.Kind.TEXT,
        "name:date": places.Kind.DATE,
        "name:choice": places.Kind.CHOICE,
        "name:checkbox": places.Kind.CHECKBOX,
    }
    written = order.Order(values=values, kinds=kinds, dates=[])
    return request(sample.build(), written)


def main() -> None:
    """Fills the file on standard input in a limited process."""
    # The process ends with its one document, and looking for unused cycles
    # among hundreds of thousands of places costs seconds of its time limit.
    gc.disable()
    isolated.run(
        make,
        lambda: make(sample_request()).startswith(b"PK"),
        results.refused(*refusals.TOO_LARGE).model_dump_json().encode(),
        ALARM_SECONDS,
    )


if __name__ == "__main__":
    main()
