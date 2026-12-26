"""Judges the addresses a document holds."""

import re
import urllib.parse

# Web, email and phone addresses.
SCHEMES = ("http", "https", "mailto", "tel")
_SCHEME = re.compile(r"([A-Za-z][A-Za-z0-9+.-]*):")


def is_allowed_link(address: str) -> bool:
    """Checks an address that a reader can follow.

    Returns:
        True for a web, email or phone address, or a place in the document.
    """
    address = address.strip()
    if not address or address.startswith("#"):
        return True
    scheme = _SCHEME.match(address)
    return scheme is not None and scheme[1].lower() in SCHEMES


def is_local_template(address: str) -> bool:
    """Checks that a template's address is a path on a local drive.

    Returns:
        True if it starts with a drive letter, or with file:/// and a folder,
        and is not encoded twice.
    """
    decoded = urllib.parse.unquote(address)
    if re.search(r"%[0-9A-Fa-f]{2}", decoded):
        return False
    path = decoded.replace("\\", "/")
    return bool(
        re.match(r"[A-Za-z]:/", path)
        or re.match(r"file:///[^/?]+/[^/]", path, re.IGNORECASE)
    )


def is_address(target: str) -> bool:
    """Checks whether a target inside the file is an address instead.

    Returns:
        True if it has a scheme or names a server.
    """
    path = urllib.parse.unquote(target).strip().replace("\\", "/")
    return path.startswith("//") or _SCHEME.match(path) is not None
