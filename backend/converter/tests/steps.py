"""Writes the steps that the app's side runs."""

import base64
import json


def number(result: dict[str, object], name: str) -> float:
    """Reads a number that a step saw.

    Returns:
        The number.

    Raises:
        TypeError: It is not one.
    """
    value = result[name]
    if not isinstance(value, int | float):
        raise TypeError(result)
    return value


def accept(seconds: float = 30) -> dict[str, object]:
    """Waits for the converter to connect and say ready.

    Returns:
        The step.
    """
    return {"op": "accept", "seconds": seconds}


def convert(act: str = "ok", **details: object) -> dict[str, object]:
    """Sends a document that tells the stand-in what to do.

    Returns:
        The step, which also reads the answer.
    """
    return {"op": "convert", "document": json.dumps({"act": act, **details})}


def document(data: bytes) -> dict[str, object]:
    """Sends a Word document, and describes the PDF that comes back.

    Returns:
        The step, which also reads the answer.
    """
    encoded = base64.b64encode(data).decode()
    return {"op": "convert", "base64": encoded, "describe": True}


def looked_at(data: bytes) -> dict[str, object]:
    """Sends a Word document, and looks at what is drawn in its PDF.

    Returns:
        The step, which also reads the answer.
    """
    encoded = base64.b64encode(data).decode()
    return {"op": "convert", "base64": encoded, "look": True}


def start(act: str = "ok", **details: object) -> dict[str, object]:
    """Sends a document without waiting for the answer.

    Returns:
        The step.
    """
    return {**convert(act, **details), "op": "start"}


def answer() -> dict[str, object]:
    """Reads the answer to a document sent before.

    Returns:
        The step.
    """
    return {"op": "answer"}


def drop() -> dict[str, object]:
    """Hangs up.

    Returns:
        The step.
    """
    return {"op": "drop"}


def send(text: str) -> dict[str, object]:
    """Sends text as it is.

    Returns:
        The step.
    """
    return {"op": "send", "text": text}


def line() -> dict[str, object]:
    """Reads one line, or notices that the converter hung up.

    Returns:
        The step.
    """
    return {"op": "line"}


def sleep(seconds: float) -> dict[str, object]:
    """Waits.

    Returns:
        The step.
    """
    return {"op": "sleep", "seconds": seconds}
