"""Checks the sign-in settings only when starting the server."""

import dataclasses
import os
import pathlib
import re
import urllib.parse

from app import errors


@dataclasses.dataclass(frozen=True, repr=False)
class Settings:
    """One installation and the provider that identifies its users."""

    address: str
    issuer: str
    client_id: str
    secret: str
    key: bytes
    group: str
    administrators: str | None
    scopes: str
    chooser: bool


def _text(name: str, default: str = "") -> str:
    value = os.environ.get("DOCGEN_" + name, default)
    if not value or value != value.strip() or not value.isprintable():
        raise errors.StartError(f"Set DOCGEN_{name} to nonempty text.")
    return value


def _url(name: str, *, path: bool) -> str:
    value = _text(name)
    try:
        url = urllib.parse.urlsplit(value)
        host = url.hostname or ""
        local = host in {"localhost", "127.0.0.1", "::1"}
        scheme = url.scheme == "https" or (local and url.scheme == "http")
        authority = "[::1]" if host == "::1" else host
        if url.port:
            authority += f":{url.port}"
        valid = scheme and value == f"{url.scheme}://{authority}{url.path}"
        if (
            valid
            and (
                local
                or all(
                    re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
                    for label in host.split(".")
                )
            )
            and (
                not url.path
                or (path and re.fullmatch(r"/[a-zA-Z0-9._~/-]*", url.path))
            )
        ):
            return value
    except ValueError:
        pass
    raise errors.StartError(
        f"Check DOCGEN_{name}. Use an HTTPS address"
        + ("." if path else " without a path.")
    )


def _file(name: str) -> bytes:
    try:
        return pathlib.Path(_text(name)).read_bytes()
    except OSError:
        raise errors.StartError(f"Cannot read DOCGEN_{name}.") from None


def _secret() -> str:
    try:
        value = _file("SIGN_IN_SECRET_FILE").decode().rstrip("\r\n")
    except UnicodeError:
        value = ""
    if not value.strip() or not value.isprintable():
        raise errors.StartError("DOCGEN_SIGN_IN_SECRET_FILE needs one secret.")
    return value


def _chooser() -> bool:
    value = os.environ.get("DOCGEN_SIGN_IN_CHOOSER")
    if value not in {None, "authentik"}:
        raise errors.StartError(
            "DOCGEN_SIGN_IN_CHOOSER must be authentik, or unset."
        )
    return value is not None


def read() -> Settings | None:
    """Checks all settings if any one is present, including an empty one.

    Returns:
        The settings, or None on a local installation.

    Raises:
        StartError: A setting is missing or invalid.
    """
    if not any(
        name.startswith("DOCGEN_SIGN_IN_")
        or name in {"DOCGEN_PUBLIC_ADDRESS", "DOCGEN_ACCOUNT_KEY_FILE"}
        for name in os.environ
    ):
        return None
    address = _url("PUBLIC_ADDRESS", path=False)
    # Browsers omit the default port from Host, Origin and redirect URLs.
    address = address.removesuffix(
        ":443" if address.startswith("https:") else ":80"
    )
    issuer = _url("SIGN_IN_ISSUER", path=True)
    secret = _secret()
    key = _file("ACCOUNT_KEY_FILE")
    if len(key) != 32 or key == secret.encode():
        raise errors.StartError(
            "DOCGEN_ACCOUNT_KEY_FILE needs an independent 32-byte key."
        )
    scopes = _text("SIGN_IN_SCOPES", "openid profile")
    if "openid" not in scopes.split() or not re.fullmatch(
        r"[!#-\[\]-~]+(?: [!#-\[\]-~]+)*", scopes
    ):
        raise errors.StartError("Include openid in DOCGEN_SIGN_IN_SCOPES.")
    return Settings(
        address,
        issuer,
        _text("SIGN_IN_CLIENT_ID"),
        secret,
        key,
        _text("SIGN_IN_GROUP"),
        _text("SIGN_IN_ADMIN_GROUP")
        if "DOCGEN_SIGN_IN_ADMIN_GROUP" in os.environ
        else None,
        scopes,
        _chooser(),
    )
