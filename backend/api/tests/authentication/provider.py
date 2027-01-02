"""Answers discovery, code and key requests as a synthetic provider."""

import asyncio
import base64
import hashlib
import time
import urllib.parse

from fastapi import testclient
import httpx2
from joserfc import jwk
from joserfc import jwt

ADDRESS = "https://app.example.org"
ISSUER = "https://login.example.org/tenant/"
KEY = jwk.RSAKey.generate_key()


class Provider:
    """Issues real signed tokens with test-controlled claims."""

    def __init__(self) -> None:
        """Starts with a recent login and a trusted key."""
        self.claims: dict[str, object] = {}
        self.signer = KEY
        self.key_requests = 0
        self.challenge = ""
        self.nonce = ""
        self.token = ""
        self.unavailable = False
        self.algorithm = "RS256"
        self.silent = False
        self.now = int(time.time())

    async def after_issue(self) -> None:
        """Lets tests interleave a logout before delivery of a token."""

    async def respond(self, request: httpx2.Request) -> httpx2.Response:
        """Returns an answer or waits for the caller to time out."""
        if self.silent:
            await asyncio.sleep(11)
        response = self.answer(request)
        if request.url.path.endswith("token"):
            await self.after_issue()
        return response

    def answer(self, request: httpx2.Request) -> httpx2.Response:
        """Returns one provider response.

        Raises:
            ConnectError: The test made the provider unavailable.
        """
        if self.unavailable:
            raise httpx2.ConnectError("cannot reach provider")
        if request.url.path.endswith("openid-configuration"):
            return httpx2.Response(
                200,
                json={
                    "issuer": ISSUER,
                    "authorization_endpoint": ISSUER + "authorize",
                    "token_endpoint": ISSUER + "token",
                    "jwks_uri": ISSUER + "keys",
                    "id_token_signing_alg_values_supported": [
                        "RS256",
                        "HS256",
                        "none",
                    ],
                },
            )
        if request.url.path.endswith("keys"):
            self.key_requests += 1
            return httpx2.Response(
                200, json={"keys": [KEY.as_dict(private=False)]}
            )
        assert str(request.url) == ISSUER + "token"
        body = urllib.parse.parse_qs(request.content)
        verifier = body[b"code_verifier"][0]
        assert (
            base64.urlsafe_b64encode(hashlib.sha256(verifier).digest())
            .decode()
            .rstrip("=")
            == self.challenge
        )
        claims = {
            "iss": ISSUER,
            "sub": "subject-1",
            "aud": "app",
            "iat": self.now,
            "exp": self.now + 3600,
            "auth_time": self.now,
            "nonce": self.nonce,
            "groups": ["staff"],
            "name": "Sample Person",
            "sid": "first",
        } | self.claims
        self.token = sign(
            {k: v for k, v in claims.items() if v is not None},
            self.algorithm,
            self.signer,
        )
        return httpx2.Response(
            200,
            json={
                "token_type": "Bearer",
                "access_token": "made-up-access",
                "id_token": self.token,
            },
        )

    def start(
        self, client: testclient.TestClient, method: str | None = None
    ) -> str:
        """Returns the state after opening sign-in."""
        response = client.get(
            "/api/session/login" + (f"?method={method}" if method else "")
        )
        assert response.status_code == 303
        redirect = urllib.parse.urlsplit(response.headers["location"])
        assert redirect.path == "/tenant/authorize"
        query = urllib.parse.parse_qs(redirect.query)
        assert query["redirect_uri"] == [ADDRESS + "/api/session/callback"]
        assert query["max_age"] == ["43200"]
        assert query["code_challenge_method"] == ["S256"]
        self.challenge = query["code_challenge"][0]
        self.nonce = query["nonce"][0]
        return query["state"][0]

    def login(
        self, client: testclient.TestClient, method: str | None = None
    ) -> str:
        """Returns the redirect after a full code flow."""
        state = self.start(client, method)
        response = client.get(
            "/api/session/callback", params={"state": state, "code": "made-up"}
        )
        assert response.status_code == 303
        return response.headers["location"]


def sign(
    claims: dict[str, object], algorithm: str, key: jwk.RSAKey = KEY
) -> str:
    """Returns a synthetic signed or unsigned token."""
    if algorithm == "none":
        payload = jwt.encode({"alg": "RS256"}, claims, key).split(".")[1]
        return "eyJhbGciOiJub25lIn0." + payload + "."
    if algorithm == "HS256":
        return jwt.encode({"alg": "HS256"}, claims, jwk.OctKey.generate_key())
    return jwt.encode({"alg": algorithm}, claims, key, algorithms=[algorithm])
