"""Waits for the client of a request to leave."""

import fastapi


async def wait(request: fastapi.Request) -> None:
    """Returns once the client has left.

    Args:
        request: The request, whose body has been read.
    """
    while (await request.receive())["type"] != "http.disconnect":
        pass
