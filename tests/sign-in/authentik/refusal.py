"""Refuses every request for Microsoft sign-in in the loopback trial."""

from urllib import parse

import fastapi
from fastapi import responses

app = fastapi.FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/keys.json")
def keys() -> dict[str, list[str]]:
    """Returns an empty key set for the source configuration check."""
    return {"keys": []}


@app.get("/authorize")
def refuse(state: str, redirect_uri: str, client_id: str) -> responses.Response:
    """Returns a cancellation only to the trial callback."""
    callback = "http://localhost:18559/source/oauth/callback/entra-id/"
    if not state or redirect_uri != callback or client_id != "trial":
        return responses.Response(status_code=400)
    query = parse.urlencode(
        {
            "error": "access_denied",
            "error_description": "Sign-in cancelled. Try again.",
            "state": state,
        }
    )
    return responses.RedirectResponse(callback + "?" + query, status_code=303)
