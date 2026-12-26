"""Talks to the app through the port that it publishes."""

import http.client
import json
import urllib.parse

from container_checks import failures

HOST = "127.0.0.1"
WORD_TYPE = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
)


def connect(port: int) -> http.client.HTTPConnection:
    """Opens a connection to the app.

    Returns:
        The connection.
    """
    return http.client.HTTPConnection(HOST, port, timeout=90)


def exchange(
    port: int,
    method: str,
    path: str,
    body: bytes = b"",
    content_type: str = WORD_TYPE,
) -> tuple[int, bytes]:
    """Sends one request.

    Returns:
        The status and the body's bytes.
    """
    connection = connect(port)
    try:
        connection.request(method, path, body, {"Content-Type": content_type})
        response = connection.getresponse()
        return response.status, response.read()
    finally:
        connection.close()


def request(
    port: int,
    method: str,
    path: str,
    body: bytes = b"",
    content_type: str = WORD_TYPE,
) -> tuple[int, str]:
    """Sends one request that is answered with text.

    Returns:
        The status and the body.
    """
    status, answer = exchange(port, method, path, body, content_type)
    return status, answer.decode()


def upload_path(name: str) -> str:
    """Gives the path that uploads a file of this name.

    Returns:
        The path.
    """
    return f"/api/templates?filename={urllib.parse.quote(name)}"


def field(body: str, key: str) -> str:
    """Reads one text value from an answer.

    Returns:
        The value.

    Raises:
        failures.CheckError: The answer has no such text.
    """
    answer: object = json.loads(body)
    value = answer.get(key) if isinstance(answer, dict) else None
    if not isinstance(value, str):
        raise failures.CheckError(f"the answer has no {key}: {body[:200]}")
    return value


def upload(port: int, name: str, content: bytes) -> str:
    """Uploads a file that must be accepted.

    Returns:
        The new template's ID.
    """
    status, body = request(port, "POST", upload_path(name), content)
    failures.require(status == 201, f"upload answered {status}: {body[:200]}")
    return field(body, "id")
