"""Says which template names are one name, and how an equal one is numbered."""

from collections.abc import Callable
import itertools
import unicodedata

# The longest file name that an upload takes, so the longest name of a template.
MAX_LENGTH = 255


def name_key(name: str) -> str:
    """Gives what is compared of a name.

    Returns:
        The name without capitals and extra spaces, with each accent written in
        one way. Two names are one name if their keys are equal.
    """
    # Unicode asks to take the letters apart before their case is folded.
    folded = unicodedata.normalize("NFD", name).casefold()
    return " ".join(unicodedata.normalize("NFC", folded).split())


def numbered(name: str, number: int) -> str:
    """Puts a number behind a name, as in "Invoice (2)".

    Returns:
        The name and the number. A long name is shortened, so that both are no
        longer than a name can be.
    """
    suffix = f" ({number})"
    return name[: MAX_LENGTH - len(suffix)].rstrip() + suffix


def free(name: str, is_taken: Callable[[str], bool]) -> str:
    """Numbers a name if it is taken.

    Args:
        name: The wanted name.
        is_taken: Whether a name is taken.

    Returns:
        The name, or the first numbered one that is not taken.
    """
    if not is_taken(name):
        return name
    others = (numbered(name, number) for number in itertools.count(2))
    return next(other for other in others if not is_taken(other))
