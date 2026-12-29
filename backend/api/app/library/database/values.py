"""The plain values that the database's operations give their callers."""

import dataclasses
import typing

from app import api_models


@dataclasses.dataclass(frozen=True, repr=False)
class Account:
    """The signed-in account for one operation. None means sign-in is off."""

    issuer: str
    subject: str
    name: str
    is_administrator: bool


class Contents(typing.NamedTuple):
    """What a database holds, as far as a start needs to know.

    Attributes:
        is_blank: True if it is missing, or nothing was ever written to it.
        has_template: True if it has at least one template.
    """

    is_blank: bool
    has_template: bool


class StoredFile(typing.NamedTuple):
    """The file of a template.

    Attributes:
        sha256: Its fingerprint.
        size: Its length in bytes.
    """

    sha256: str
    size: int


class Binned(typing.NamedTuple):
    """A template that is in the recycle bin.

    Attributes:
        same_name: The template in the gallery with the same name, if any.
    """

    same_name: api_models.TemplateName | None
