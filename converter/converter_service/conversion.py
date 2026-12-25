"""Runs LibreOffice on one document until it ends."""

import os
import pathlib
import shutil

PROGRAM = "/usr/lib/libreoffice/program/soffice.bin"
PROFILE = pathlib.Path("/opt/docgen/profile")
WORK = pathlib.Path("/tmp/docgen")
RESULT = WORK / "document.pdf"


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
    return os.posix_spawn(PROGRAM, command, environment, file_actions=silenced)


def run(document: bytes) -> int:
    """Converts one document.

    Returns:
        The process number of LibreOffice, which has ended.
    """
    process = _start(_prepare(document))
    handle = os.pidfd_open(process)
    os.waitid(os.P_PIDFD, handle, os.WEXITED | os.WNOWAIT)
    os.close(handle)
    return process
