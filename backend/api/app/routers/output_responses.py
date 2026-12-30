"""Describes how a client receives the result of generation."""

CAPACITY = (
    " With sign-in on, server_busy also applies if two "
    "outputs across both formats are already active, from "
    "admission through transfer."
)


def success(media_type: str) -> dict[str, object]:
    """Returns the local and signed-in response descriptions."""
    return {
        "description": (
            "With sign-in off, the finished file. With sign-in on, "
            "an ASCII text/plain stream only. After generation the "
            "server immediately flushes `ready <id>\\n` with a fresh "
            "random lowercase UUIDv4 independent of identity. Keep "
            "the POST open and navigate an iframe to "
            "/api/downloads/{request_id} using that ID within 15 "
            "seconds of readiness. The final line is `released\\n` on"
            " claim or `expired\\n` on expiry if still connected. "
            "Each \\n is one LF. Release confirms authorization only."
            " The browser can still block or cancel the save. "
            "Disconnect, cancellation, logout, restart or failure "
            "ends any pending claim. Never redirect, compress, "
            "buffer or cache this stream."
        ),
        "content": {
            media_type: {"schema": {"type": "string", "format": "binary"}},
            "text/plain": {"schema": {"type": "string"}},
        },
    }
