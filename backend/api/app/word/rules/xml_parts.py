"""Applies the rules to one XML part of a Word package."""

from lxml import etree

from app import errors
from app.word import markup
from app.word import refusals
from app.word.rules import drawings
from app.word.rules import instructions

# LibreOffice reads the Strict namespace as Word's own.
_CONTROLS = (
    f"{markup.WORD}control",
    "{http://purl.oclc.org/ooxml/wordprocessingml/main}control",
)


def _check_mail_merge(root: etree._Element) -> None:
    sources = (
        f"{markup.WORD}query",
        f"{markup.WORD}connectString",
        f"{markup.WORD}dataSource",
        f"{markup.WORD}headerSource",
        f"{markup.WORD}odso",
    )
    for merge in root.iter(f"{markup.WORD}mailMerge"):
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
    ole = f"{markup.OFFICE_VML}OLEObject"
    if next(root.iter(ole), None) is not None:
        raise errors.RefusedError(*refusals.EMBEDDED_OBJECT)
    # LibreOffice finds the file that these bring in by the ID alone, whatever
    # the relationship says it is.
    imported = root.iter("{*}altChunk", "{*}subDoc", *_CONTROLS)
    if next(imported, None) is not None:
        raise errors.RefusedError(*refusals.EMBEDDED_OBJECT)
    # It holds web page code, which Word runs to play the video.
    if next(root.iter("{*}webVideoPr"), None) is not None:
        raise errors.RefusedError(*refusals.ONLINE_VIDEO)
    instructions.check(root)
    _check_mail_merge(root)
    drawings.check(name, root)
