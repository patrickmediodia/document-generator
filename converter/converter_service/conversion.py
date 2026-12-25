"""Runs LibreOffice on one document until it ends, is stopped or too slow."""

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
SECONDS = 20


def _prepare(document: bytes) -> tuple[str, ...]:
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
        "pdf:writer_pdf_Export",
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


def run(document: bytes, connection: socket.socket) -> int | None:
    """Starts a conversion, and waits for whatever comes first.

    The program may still run afterwards, so the caller must end it.

    Returns:
        The process number of LibreOffice, or nothing if it never started.
    """
    try:
        process = _start(_prepare(document))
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
