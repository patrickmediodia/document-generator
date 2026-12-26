#!/usr/local/bin/python3
"""Stands at LibreOffice's place and does what the document asks.

A document that is not JSON asks for an ordinary conversion.
"""

from collections.abc import Callable
import errno
import hashlib
import json
import os
import pathlib
import sys
import time

import clutter
import harm
import meddling


def _request(document: bytes) -> dict[str, object]:
    if not document.startswith(b"{"):
        return {"act": "ok"}
    request: object = json.loads(document)
    if not isinstance(request, dict):
        raise TypeError(request)
    return request


def _write(result: pathlib.Path, text: str) -> None:
    result.write_bytes(b"%PDF-" + text.encode())


def _ordinary(document: bytes, result: pathlib.Path) -> None:
    _write(result, hashlib.sha256(document).hexdigest())


def _number(request: dict[str, object], name: str) -> float:
    value = request[name]
    if not isinstance(value, int | float):
        raise TypeError(value)
    return value


def _use_up_the_memory() -> None:
    held = []
    while True:
        held.append(bytearray(b"x") * (16 << 20))


def _report(result: pathlib.Path, seen: dict[str, object]) -> None:
    _write(result, json.dumps(seen))


def _text(request: dict[str, object], name: str) -> str:
    return str(request[name])


# What a document can ask for that only tells what was seen.
_SEEN: dict[str, Callable[[dict[str, object]], dict[str, object]]] = {
    "outside_group": lambda _: harm.leave_the_group(),
    "signal": lambda _: harm.signal_the_service(),
    "read_service": lambda _: harm.read_the_service(),
    "shared": lambda _: harm.write_the_shared_folder(),
    "network": lambda _: harm.reach_the_network(),
    "leave": lambda _: harm.leave_files(),
    "find": lambda request: harm.find(str(request["backwards"])),
    "shared_memory": lambda request: harm.keep_shared_memory(
        str(request["kind"])
    ),
    "meddle": lambda request: meddling.change(_text(request, "kind")),
    "meddle_refused": lambda _: meddling.try_what_is_refused(),
    "starve": lambda request: meddling.starve(
        int(_number(request, "spinners")), _number(request, "seconds")
    ),
    "lower_session": lambda _: meddling.lower_the_session(),
    "deep": lambda request: clutter.deep(
        _text(request, "place"), int(_number(request, "depth"))
    ),
    "awkward": lambda request: clutter.awkward(
        _text(request, "place"), int(_number(request, "files"))
    ),
    "fill": lambda request: clutter.fill(
        _text(request, "place"),
        int(_number(request, "files")),
        _number(request, "seconds"),
    ),
    "list_places": lambda _: clutter.list_places(),
}


def _harm(request: dict[str, object], result: pathlib.Path) -> None:
    """Tries what the document asks for.

    Raises:
        ValueError: The document asks for nothing known.
    """
    match request["act"]:
        case "pipe":
            harm.keep_connecting()
            os.mkfifo(result)
        case "link":
            harm.copy_to_link(result)
        case "connect":
            harm.keep_connecting()
            time.sleep(1)
            _report(result, {})
        case "hold":
            _report(result, {})
            harm.hold_the_result(result)
        case act if isinstance(act, str) and act in _SEEN:
            try:
                seen = _SEEN[act](request)
            except OSError as error:
                # The service hides what LibreOffice says, so tell it here.
                seen = {"stopped by": errno.errorcode[error.errno or 0]}
            _report(result, seen)
        case act:
            raise ValueError(act)


def _act(
    request: dict[str, object], document: bytes, result: pathlib.Path
) -> None:
    """Does what the document asks."""
    match request["act"]:
        case "ok":
            _ordinary(document, result)
        case "sleep":
            time.sleep(_number(request, "seconds"))
            _ordinary(document, result)
        case "size":
            _write(result, "x" * (int(_number(request, "bytes")) - 5))
        case "crash":
            _ordinary(document, result)
            sys.exit(1)
        case "memory":
            _use_up_the_memory()
        case "text":
            result.write_bytes(b"This is not a PDF.")
        case _:
            _harm(request, result)


def main() -> None:
    """Reads the arguments that the service gives LibreOffice."""
    folder = pathlib.Path(sys.argv[sys.argv.index("--outdir") + 1])
    source = pathlib.Path(sys.argv[-1])
    document = source.read_bytes()
    result = folder / f"{source.stem}.pdf"
    _act(_request(document), document, result)


if __name__ == "__main__":
    main()
