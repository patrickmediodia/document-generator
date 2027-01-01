"""Creates one OpenID client and session registry per running application."""

import asyncio
from collections.abc import AsyncIterator
import contextlib
import logging
import secrets
import time

from authlib.integrations import starlette_client
import fastapi
from joserfc import jwk

from app import config as app_config
from app.authentication import downloads
from app.authentication import places
from app.authentication import registry
from app.authentication import settings

PREVIEWS_BUSY = "Many previews are being sent. Try again later."
_OWN_PREVIEWS_FULL = (
    "You already have several previews loading. Wait for one to finish, then "
    "try again."
)


class Installation:
    """Holds the configured provider and its live sessions."""

    def __init__(
        self,
        config: settings.Settings,
        transfers_per_person: int,
        transfers: int,
    ) -> None:
        """Defers discovery until a browser starts signing in."""
        self.config = config
        self.cookie_key = secrets.token_urlsafe(32)
        self.registry = registry.Registry()
        self.outputs = downloads.Outputs(transfers_per_person, transfers)
        self.previews = places.Places(
            transfers_per_person, transfers, _OWN_PREVIEWS_FULL, PREVIEWS_BUSY
        )
        # Authlib's debug messages can include a PKCE verifier.
        logging.getLogger("authlib.integrations.base_client.sync_app").setLevel(
            logging.WARNING
        )
        self.provider = self._client()
        self._refresh_lock = asyncio.Lock()
        self._last_refresh: float | None = None

    async def refresh_logout_keys(self) -> jwk.KeySet:
        """Returns the keys, forcing at most one refresh per five seconds."""
        missed_at = time.monotonic()
        async with self._refresh_lock:
            # Share a fetch started after this miss. An earlier fetch could
            # predate a second key change, so wait for the next allowed one.
            force = (
                self._last_refresh is None or self._last_refresh <= missed_at
            )
            if force:
                if self._last_refresh is not None:
                    delay = self._last_refresh + 5 - time.monotonic()
                    if delay > 0:
                        await asyncio.sleep(delay)
                self._last_refresh = time.monotonic()
            async with asyncio.timeout(5):
                keys = await self.provider.fetch_jwk_set(force=force)
            return jwk.KeySet.import_key_set(keys)

    def _client(self) -> starlette_client.StarletteOAuth2App:
        config = self.config
        return starlette_client.StarletteOAuth2App(
            starlette_client.StarletteIntegration("provider"),
            name="provider",
            client_id=config.client_id,
            client_secret=config.secret,
            issuer=config.issuer,
            server_metadata_url=config.issuer.rstrip("/")
            + "/.well-known/openid-configuration",
            client_kwargs={
                "scope": config.scopes,
                "code_challenge_method": "S256",
                "timeout": 5,
                "trust_env": False,
            },
        )

    async def discover(self, *, refresh: bool = False) -> None:
        """Accepts only the registered default ID token algorithm.

        Raises:
            ValueError: A provider endpoint would downgrade HTTPS.
        """
        # Check availability before redirecting. Keep the current keys for
        # logout if the provider has stopped responding.
        provider = self._client() if refresh else self.provider
        metadata = await provider.load_server_metadata()
        for name in ("authorization_endpoint", "token_endpoint", "jwks_uri"):
            url = metadata.get(name)
            if not isinstance(url, str) or not (
                url.startswith("https://")
                or (
                    self.config.issuer.startswith("http://")
                    and url.startswith("http://")
                )
            ):
                raise ValueError
        metadata["id_token_signing_alg_values_supported"] = ["RS256"]
        self.provider = provider


@contextlib.asynccontextmanager
async def lifespan(
    application: fastapi.FastAPI,
) -> AsyncIterator[dict[str, Installation | None]]:
    """Checks settings once and discards sessions on shutdown.

    Yields:
        The installation shared by requests until the server stops.
    """
    del application  # The server supplies the state on each request.
    config = settings.read()
    yield {
        "installation": Installation(config, *app_config.read_transfer_limits())
        if config
        else None
    }


def active(request: fastapi.Request) -> Installation | None:
    """Returns the installation checked by the request middleware."""
    value = request.state.installation
    return value if isinstance(value, Installation) else None


def key(request: fastapi.Request) -> str:
    """Returns the lookup key of the browser cookie."""
    return registry.fingerprint(request.cookies.get(registry.COOKIE, ""))
