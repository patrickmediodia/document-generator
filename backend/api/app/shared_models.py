"""Generated from openapi.yaml by datamodel-code-generator."""

# Generated source follows the model generator's class and import conventions.
# pylint: disable=missing-class-docstring,direct-symbol-import

from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel
from pydantic import Field
from pydantic import RootModel
from pydantic import StrictBool


class CheckboxField(BaseModel):
    id: str = Field(..., title="Id")
    label: str = Field(..., title="Label")
    occurrences: int = Field(..., ge=0, title="Occurrences")
    type: Literal["checkbox"] = Field(..., title="Type")
    checked: StrictBool = Field(
        False,
        description="Whether the template has every box of this name ticked.",
        title="Checked",
    )
    differs: StrictBool = Field(
        False,
        description="Whether only some boxes of this name are ticked.",
        title="Differs",
    )


class ChoiceOption(BaseModel):
    label: str = Field(..., title="Label")
    value: str = Field(..., title="Value")


class DateField(BaseModel):
    id: str = Field(..., title="Id")
    label: str = Field(..., title="Label")
    occurrences: int = Field(..., ge=0, title="Occurrences")
    type: Literal["date"] = Field(..., title="Type")
    date_format: str | None = Field(..., title="Date Format")
    start: str = Field(
        "",
        description="The template's date as YYYY-MM-DD, or empty.",
        title="Start",
    )


class ErrorCode(StrEnum):
    INVALID_REQUEST = "invalid_request"
    REQUEST_NOT_ALLOWED = "request_not_allowed"
    LOGIN_REQUIRED = "login_required"
    NOT_PERMITTED = "not_permitted"
    ACCOUNT_CHANGED = "account_changed"
    TEMPLATE_NOT_FOUND = "template_not_found"
    TEMPLATE_IN_RECYCLE_BIN = "template_in_recycle_bin"
    FILE_TOO_LARGE = "file_too_large"
    UNSUPPORTED_MEDIA_TYPE = "unsupported_media_type"
    NOT_WORD_DOCUMENT = "not_word_document"
    DAMAGED_FILE = "damaged_file"
    CONTENTS_TOO_LARGE = "contents_too_large"
    CONTAINS_MACROS = "contains_macros"
    UNSAFE_CONTENT = "unsafe_content"
    NO_FIELDS = "no_fields"
    FIELD_CONFLICT = "field_conflict"
    STORAGE_UNAVAILABLE = "storage_unavailable"
    TEMPLATE_FILE_DAMAGED = "template_file_damaged"
    LIBRARY_FULL = "library_full"
    DISK_FULL = "disk_full"
    CHECK_FAILED = "check_failed"
    SERVER_BUSY = "server_busy"
    ANSWERS_TOO_LARGE = "answers_too_large"
    INVALID_ANSWERS = "invalid_answers"
    CONVERSION_FAILED = "conversion_failed"
    CONVERTER_UNAVAILABLE = "converter_unavailable"


class NoticeCode(StrEnum):
    MALFORMED_MARKER = "malformed_marker"
    UNSUPPORTED_CONTROL = "unsupported_control"
    LOCKED_CONTENT = "locked_content"
    DIFFERING_CHECKBOXES = "differing_checkboxes"
    MARKER_IN_EQUATION = "marker_in_equation"
    STARTS_EMPTY = "starts_empty"
    DIFFERING_TITLES = "differing_titles"
    NAME_LEFT = "name_left"


class TemplateName(BaseModel):
    id: UUID = Field(..., title="Id")
    name: str = Field(..., title="Name")


class TextField(BaseModel):
    id: str = Field(..., title="Id")
    label: str = Field(..., title="Label")
    occurrences: int = Field(..., ge=0, title="Occurrences")
    type: Literal["text"] = Field(..., title="Type")
    start: str = Field(
        "",
        description="The text that the template's control holds, or empty.",
        title="Start",
    )


class ChoiceField(BaseModel):
    id: str = Field(..., title="Id")
    label: str = Field(..., title="Label")
    occurrences: int = Field(..., ge=0, title="Occurrences")
    type: Literal["choice"] = Field(..., title="Type")
    allows_other: StrictBool = Field(..., title="Allows Other")
    options: list[ChoiceOption] = Field(..., title="Options")
    start: str = Field(
        "",
        description="What the template's list control shows, or empty.",
        title="Start",
    )


class Notice(BaseModel):
    code: NoticeCode
    message: str = Field(..., title="Message")


class TemplateField(
    RootModel[TextField | DateField | ChoiceField | CheckboxField]
):
    root: TextField | DateField | ChoiceField | CheckboxField = Field(
        ..., discriminator="type", title="TemplateField"
    )
