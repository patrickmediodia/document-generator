"""What a check of one document answers."""

from typing import Annotated, Literal

import pydantic

from app import shared_models
from app.word.fields import date_styles
from app.word.fields import field_list

MAX_MESSAGE_LENGTH = 1_000
_Code = shared_models.ErrorCode


class Accepted(pydantic.BaseModel, extra="forbid"):
    """What was found in a document that can be used."""

    fields: Annotated[
        list[shared_models.TemplateField],
        pydantic.Field(min_length=1, max_length=field_list.MAX_FIELDS),
    ]
    notices: Annotated[
        list[shared_models.Notice],
        pydantic.Field(max_length=field_list.MAX_NOTICES),
    ]
    # What filling needs: how many places each field fills, and how dates are
    # written.
    place_counts: Annotated[
        dict[str, int], pydantic.Field(max_length=field_list.MAX_FIELDS)
    ] = pydantic.Field(default_factory=dict)
    dates: Annotated[
        list[date_styles.DateUse],
        pydantic.Field(max_length=date_styles.MAX_STYLES),
    ] = pydantic.Field(default_factory=list)
    # The fields whose controls have different titles.
    differing_titles: Annotated[
        list[str], pydantic.Field(max_length=field_list.MAX_FIELDS)
    ] = pydantic.Field(default_factory=list)


class Refused(pydantic.BaseModel, extra="forbid"):
    """Why a document cannot be used."""

    code: Literal[
        _Code.NOT_WORD_DOCUMENT,
        _Code.DAMAGED_FILE,
        _Code.CONTENTS_TOO_LARGE,
        _Code.CONTAINS_MACROS,
        _Code.UNSAFE_CONTENT,
        _Code.NO_FIELDS,
        _Code.FIELD_CONFLICT,
    ]
    message: Annotated[str, pydantic.Field(max_length=MAX_MESSAGE_LENGTH)]


Result = Accepted | Refused


def refused(code: shared_models.ErrorCode, message: str) -> Refused:
    """Builds the answer for a document that cannot be used.

    Returns:
        The answer.
    """
    return Refused.model_validate({"code": code, "message": message})
