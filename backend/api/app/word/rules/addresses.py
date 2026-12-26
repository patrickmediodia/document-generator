"""Judges the addresses a document holds."""

import re
import urllib.parse

# Web, email and phone addresses.
SCHEMES = ("http", "https", "mailto", "tel")
_SCHEME = re.compile(r"([A-Za-z][A-Za-z0-9+.-]*):")
_DRIVE = re.compile("[A-Za-z]:")
# The folders at the top of a macOS or Linux disk. Windows reads any other
# first name after file:/// as it likes, also as a device that reaches another
# computer.
_TOP_FOLDERS = frozenset(
    (
        *("applications", "home", "library", "media", "mnt", "opt"),
        *("private", "root", "run", "data", "srv", "tmp", "users", "usr"),
        *("var", "volumes"),
    )
)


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


def _steps_out(name: str) -> bool:
    """Checks for "." and "..", also with the dots and spaces Windows drops.

    Returns:
        True if the name can lead out of the folders before it.
    """
    return name.startswith(".") and not name.strip(". ")


def _is_file_on_drive(path: str) -> bool:
    """Judges what follows file:/// in an address.

    Returns:
        True if it starts with a drive letter or a top folder of macOS or Linux,
        goes on, and never steps out of a folder.
    """
    names = path.split("/")
    first = names[0]
    return (
        len(names) > 1
        and bool(names[1])
        and (bool(_DRIVE.fullmatch(first)) or first.lower() in _TOP_FOLDERS)
        and not any(map(_steps_out, names))
    )


def is_local_template(address: str) -> bool:
    """Checks that a template's address is a path on a local drive.

    Returns:
        True for a drive letter and a path, or file:/// with a drive letter or
        a top folder of macOS or Linux, not encoded twice and without control
        characters.
    """
    decoded = urllib.parse.unquote(address)
    if re.search(r"%[0-9A-Fa-f]{2}|[\x00-\x1f]", decoded):
        return False
    path = decoded.replace("\\", "/")
    if re.match(r"[A-Za-z]:/", path):
        return True
    file = re.match(r"file:///(.*)", path, re.IGNORECASE)
    return file is not None and _is_file_on_drive(file[1])


def is_address(target: str) -> bool:
    """Checks whether a target inside the file is an address instead.

    Returns:
        True if it has a scheme or names a server.
    """
    path = urllib.parse.unquote(target).strip().replace("\\", "/")
    return path.startswith("//") or _SCHEME.match(path) is not None
