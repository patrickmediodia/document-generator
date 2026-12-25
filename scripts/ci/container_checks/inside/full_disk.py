"""Starts the app, fills the disk under its library and starts it again.

The library is on the disk at /full, which is small. Prints "ok", or what is
wrong.
"""

import errno
import http.client
import os
import pathlib
import signal
import subprocess
import time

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


def start() -> subprocess.Popen[str]:
    """Starts the app and waits until it answers or ends.

    Returns:
        Its process.
    """
    app = subprocess.Popen(
        ["uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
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


def main() -> None:
    """Runs the check."""
    app = start()
    ask("POST", "/api/templates?filename=Kept.docx", sample.build())
    stop(app)
    fill()
    app = start()
    try:
        listed = ask("GET", "/api/templates")
    except OSError as error:
        listed = str(error).encode()
    logged = stop(app)
    if b"Kept" in listed and "The disk is full" in logged:
        print("ok")
    else:
        print(f"listed {listed!r}, logged {logged[-1500:]}")


main()
