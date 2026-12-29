"""Turns a tag, title or marker into a name, a key and a label."""

MAX_LENGTH = 100


def read(text: str) -> str:
    """Checks a tag, title or marker name.

    Returns:
        The name with single spaces, or an empty string if it cannot be one.
    """
    if any(mark in text for mark in "{}\t\n\r"):
        return ""
    name = " ".join(text.split())
    return name if len(name) <= MAX_LENGTH else ""


def _words(name: str) -> str:
    return " ".join(name.replace("_", " ").split())


def key(name: str) -> str:
    """Normalizes a name for matching.

    Returns:
        The name without underscores, extra spaces or case.
    """
    return _words(name).casefold()


def label(name: str) -> str:
    """Turns a name into the label that people see.

    Returns:
        The label.
    """
    words = _words(name)
    return words[:1].upper() + words[1:]
