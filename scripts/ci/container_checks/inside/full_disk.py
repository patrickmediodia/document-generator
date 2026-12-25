"""Puts a library on a small disk, fills the disk and starts the app on it.

The disk at /full is small. The library is made elsewhere, as the app takes no
upload there. Prints "ok", or what is wrong.
"""

import errno
import http.client
import io
import os
import pathlib
import shutil
import signal
import subprocess
import tempfile
import time
import zipfile

from app.word import sample

DISK = pathlib.Path("/full")
WORD_TYPE = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
)


def ask(method: str, path: str, body: bytes = b"") -> bytes:
    """Sends the app one request.

    Returns:
        The answer's body.

    Raises:
        OSError: The app does not answer.
    """
    connection = http.client.HTTPConnection("127.0.0.1", 8000, timeout=5)
    try:
        headers = {"Content-Type": WORD_TYPE} if body else {}
        connection.request(method, path, body or None, headers)
        return connection.getresponse().read()
    finally:
        connection.close()


def start(library: pathlib.Path) -> subprocess.Popen[str]:
    """Starts the app on a library and waits until it answers or ends.

    Returns:
        Its process.
    """
    app = subprocess.Popen(
        ["uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        env={**os.environ, "DOCGEN_DATA_DIR": str(library)},
    )
    for _ in range(300):
        try:
            ask("GET", "/api/health")
        except OSError:
            if app.poll() is not None:
                break
            time.sleep(0.1)
        else:
            break
    return app


def stop(app: subprocess.Popen[str]) -> str:
    """Stops the app.

    Returns:
        What it logged.
    """
    app.send_signal(signal.SIGTERM)
    return app.communicate(timeout=30)[0]


def fill() -> None:
    """Writes until the disk has no room left.

    Raises:
        OSError: Writing fails for another reason.
    """
    descriptor = os.open(DISK / "ballast", os.O_WRONLY | os.O_CREAT, 0o600)
    size = 65536
    while size:
        try:
            os.write(descriptor, bytes(size))
        except OSError as error:
            if error.errno != errno.ENOSPC:
                raise
            size //= 2
    os.close(descriptor)


def another() -> bytes:
    """Makes a document that the library does not have.

    Returns:
        The sample with a comment on its package.
    """
    content = io.BytesIO(sample.build())
    with zipfile.ZipFile(content, "a") as package:
        package.comment = b"another"
    return content.getvalue()


def main() -> None:
    """Runs the check."""
    upload = "/api/templates?filename=Kept.docx"
    # On the roomy disk of the container itself.
    seed = pathlib.Path(tempfile.mkdtemp())
    app = start(seed)
    ask("POST", upload, sample.build())
    stop(app)
    library = pathlib.Path(os.environ["DOCGEN_DATA_DIR"])
    shutil.copytree(seed, library)
    fill()
    app = start(library)
    try:
        listed = ask("GET", "/api/templates")
        refused = ask("POST", upload, another())
    except OSError as error:
        listed = refused = str(error).encode()
    logged = stop(app)
    if (
        b"Kept" in listed
        and "The disk is full" in logged
        and b"disk_full" in refused
    ):
        print("ok")
    else:
        print(f"listed {listed!r}, then {refused!r}, logged {logged[-1500:]}")


main()
