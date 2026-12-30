"""Limits the text of the lists in a document that is uploaded."""

from collections.abc import Sequence

from app import errors
from app import shared_models

# The labels and values of the options of all fields together, in characters,
# so that answers stay small.
MAX_LENGTH = 1_000_000


def require_room(fields: Sequence[shared_models.TemplateField]) -> None:
    """Refuses lists with too much text.

    Args:
        fields: The fields of the document.

    Raises:
        errors.RefusedError: The labels and values are too long together.
    """
    length = sum(
        len(option.label) + len(option.value)
        for field in fields
        if isinstance(field.root, shared_models.ChoiceField)
        for option in field.root.options
    )
    if length > MAX_LENGTH:
        raise errors.RefusedError(
            shared_models.ErrorCode.CONTENTS_TOO_LARGE,
            "The options of the document's lists hold more than "
            f"{MAX_LENGTH:,} characters in all, counting each option's text "
            "and value. Shorten the options, or split the document into "
            "smaller ones, then upload it again.",
        )
