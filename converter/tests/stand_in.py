#!/usr/local/bin/python3
"""Stands at LibreOffice's place and does what the document asks.

A document that is not JSON asks for an ordinary conversion.
"""

import hashlib
import json
import os
import pathlib
import sys
import time

# The script's own folder holds LibreOffice's place, not its neighbors.
sys.path.append("/opt/stand-in")

import harm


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


def _harm(request: dict[str, object], result: pathlib.Path) -> None:
    """Tries what the document asks for, and reports in the result.

    Raises:
        ValueError: The document asks for nothing known.
    """
    match request["act"]:
        case "outside_group":
            _report(result, harm.leave_the_group())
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
        case "signal":
            _report(result, harm.signal_the_service())
        case "read_service":
            _report(result, harm.read_the_service())
        case "shared":
            _report(result, harm.write_the_shared_folder())
        case "network":
            _report(result, harm.reach_the_network())
        case "leave":
            _report(result, harm.leave_files())
        case "find":
            _report(result, harm.find(str(request["backwards"])))
        case "shared_memory":
            _report(result, harm.keep_shared_memory(str(request["kind"])))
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
