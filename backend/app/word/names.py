"""Turns a tag, title or marker into a name, a key and a label."""

MAX_NAME_LENGTH = 100


def _key(name: str) -> str:
    """Normalizes a name for matching.

    Returns:
        The name without underscores, extra spaces or case.
    """
    return " ".join(name.replace("_", " ").split()).casefold()


def _label(name: str) -> str:
    """Turns a tag or marker name into a label.

    Returns:
        The label.
    """
    text = " ".join(name.replace("_", " ").split())
    return text[:1].upper() + text[1:]


def _valid_name(name: str) -> str:
    """Checks a tag, title or marker name.

    Returns:
        The name with single spaces, or an empty string if it cannot be one.
    """
    if any(mark in name for mark in "{}\t\n\r"):
        return ""
    name = " ".join(name.split())
    return name if len(name) <= MAX_NAME_LENGTH else ""
