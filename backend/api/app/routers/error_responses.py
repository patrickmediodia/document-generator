"""Describes the error answers of operations."""

from app import api_models


def error(description: str) -> dict[str, object]:
    """Describes one error answer.

    Returns:
        What `responses` of an operation holds for its status.
    """
    return {"model": api_models.ErrorResponse, "description": description}


ACCOUNT = {
    "parameters": [
        {
            "in": "header",
            "name": "X-Document-Account",
            "required": False,
            "description": "Required with a live sign-in. Use the "
            "account_tag that the page opened the work with.",
            "schema": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
        }
    ]
}
_ACCOUNT_CHANGE = (
    " Also returned with "
    "account_changed when a live session needs an account header and it "
    "is missing, repeated, malformed or different."
)
FORBIDDEN = error(
    "The request came from another website or host." + _ACCOUNT_CHANGE
)
DELETE_FORBIDDEN = error(
    "The request came from another website or host, or this person may not"
    " delete the template." + _ACCOUNT_CHANGE
)
PROTECTED: dict[int | str, dict[str, object]] = {
    401: error(
        "Sign-in is on, and nobody is signed in or the session has ended."
    ),
    403: FORBIDDEN,
}
