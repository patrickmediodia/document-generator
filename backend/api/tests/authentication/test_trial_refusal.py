"""Checks the branded trial's loopback Microsoft cancellation."""

import pathlib
import runpy
from urllib import parse

from fastapi import testclient


def test_trial_cancellation() -> None:
    """Checks that the stand-in returns only a fixed refusal and the state."""
    root = pathlib.Path(__file__).resolve().parents[4]
    script = root / "tests/sign-in/authentik/refusal.py"
    app = runpy.run_path(str(script))["app"]
    callback = "http://localhost:18559/source/oauth/callback/entra-id/"
    state = "original+state&code=ignored"
    with testclient.TestClient(app, follow_redirects=False) as client:
        response = client.get(
            "/authorize",
            params={
                "client_id": "trial",
                "redirect_uri": callback,
                "state": state,
                "error_description": "Provider details",
            },
        )

    assert response.status_code == 303
    location = parse.urlsplit(response.headers["location"])
    assert location._replace(query="").geturl() == callback
    assert parse.parse_qs(location.query, keep_blank_values=True) == {
        "error": ["access_denied"],
        "error_description": ["Sign-in cancelled. Try again."],
        "state": [state],
    }
