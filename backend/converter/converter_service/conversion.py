"""Runs LibreOffice on one document until it ends, is stopped or too slow."""

import json
import os
import pathlib
import select
import shutil
import signal
import socket

PROGRAM = "/usr/lib/libreoffice/program/soffice.bin"
PROFILE = pathlib.Path("/opt/docgen/profile")
WORK = pathlib.Path("/tmp/docgen")
RESULT = WORK / "document.pdf"
PICTURE = WORK / "document.png"
SECONDS = 20


def _export(size: tuple[int, int] | None) -> str:
    """Returns the fixed filter for a PDF or opaque first-page PNG."""
    if size is None:
        return "pdf:writer_pdf_Export"
    # Writer adds a final pixel on both axes.
    width, height = size
    options = {
        "PageNumber": 1,
        "PixelWidth": width - 1,
        "PixelHeight": height - 1,
    }
    params = {
        key: {"type": "long", "value": str(value)}
        for key, value in options.items()
    }
    return "png:writer_png_Export:" + json.dumps(params)


def _prepare(
    document: bytes, size: tuple[int, int] | None = None
) -> tuple[str, ...]:
    """Writes the document beside a fresh copy of the profile.

    Returns:
        The command that converts it.
    """
    WORK.mkdir()
    source = WORK / "document.docx"
    source.write_bytes(document)
    profile = WORK / "profile"
    shutil.copytree(PROFILE, profile, copy_function=shutil.copyfile)
    return (
        PROGRAM,
        f"-env:UserInstallation=file://{profile}",
        "--headless",
        "--norestore",
        "--infilter=MS Word 2007 XML",
        "--convert-to",
        _export(size),
        "--outdir",
        str(WORK),
        str(source),
    )


def _start(command: tuple[str, ...]) -> int:
    """Starts the program with nothing from the service but these settings.

    Returns:
        Its process number.
    """
    environment = {
        "HOME": str(WORK),
        "TMPDIR": str(WORK),
        "PATH": "/usr/bin:/bin",
        "LANG": "C.UTF-8",
    }
    silenced = [
        (os.POSIX_SPAWN_OPEN, stream, os.devnull, os.O_RDWR, 0)
        for stream in (0, 1, 2)
    ]
    return os.posix_spawn(
        PROGRAM,
        command,
        environment,
        file_actions=silenced,
        # A session of its own, so that it cannot reach the service's.
        setsid=True,
        setsigmask=(),
        setsigdef=(signal.SIGPIPE,),
    )


def run(
    document: bytes, connection: socket.socket, size: tuple[int, int] | None
) -> int | None:
    """Starts a conversion, and waits for whatever comes first.

    The program may still run afterwards, so the caller must end it.

    Returns:
        The process number of LibreOffice, or nothing if it never started.
    """
    try:
        process = _start(_prepare(document, size))
        # Never ahead of the service, whatever is done to its priority: an
        # idle process has no right to stop being one. Python cannot spawn
        # a program as idle, so it is made idle before it reads the document.
        os.sched_setscheduler(process, os.SCHED_IDLE, os.sched_param(0))
        handle = os.pidfd_open(process)
    except OSError:
        return None
    # Readable: the program ended, or the app spoke or hung up.
    select.select([handle, connection.fileno()], [], [], SECONDS)
    os.close(handle)
    return process
