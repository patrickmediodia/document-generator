"""Applies the rules to one XML part of a Word package."""

from lxml import etree

from app import errors
from app.word.rules import drawings
from app.word.rules import instructions
from app.word.rules import refusals

_WORD = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _check_mail_merge(root: etree._Element) -> None:
    sources = (
        f"{_WORD}query",
        f"{_WORD}connectString",
        f"{_WORD}dataSource",
        f"{_WORD}headerSource",
        f"{_WORD}odso",
    )
    for merge in root.iter(f"{_WORD}mailMerge"):
        if next(merge.iter(*sources), None) is not None:
            raise errors.RefusedError(*refusals.MAIL_MERGE)


def check(name: str, root: etree._Element) -> None:
    """Refuses what a part cannot hold.

    Args:
        name: The part's lower-case name.
        root: The part's root element.

    Raises:
        errors.RefusedError: The part holds content that is not allowed.
    """
    ole = "{urn:schemas-microsoft-com:office:office}OLEObject"
    if next(root.iter(ole), None) is not None:
        raise errors.RefusedError(*refusals.EMBEDDED_OBJECT)
    # It holds web page code, which Word runs to play the video.
    if next(root.iter("{*}webVideoPr"), None) is not None:
        raise errors.RefusedError(*refusals.ONLINE_VIDEO)
    instructions.check(root)
    _check_mail_merge(root)
    drawings.check(name, root)
