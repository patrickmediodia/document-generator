"""Generated from openapi.yaml by datamodel-code-generator."""

# Generated source follows the model generator's class and import conventions.
# pylint: disable=missing-class-docstring,direct-symbol-import

from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime
from pydantic import BaseModel
from pydantic import Field
from pydantic import RootModel


class HealthResponse(BaseModel):
    status: Literal["ok"] = Field(..., title="Status")


class CheckboxField(BaseModel):
    id: str = Field(..., title="Id")
    label: str = Field(..., title="Label")
    occurrences: int = Field(..., title="Occurrences")
    type: Literal["checkbox"] = Field(..., title="Type")
    checked: bool = Field(
        False,
        description="Whether the template has every box of this name ticked.",
        title="Checked",
    )
    differs: bool = Field(
        False,
        description="Whether some boxes of this name are ticked and others not.",
        title="Differs",
    )


class ChoiceOption(BaseModel):
    label: str = Field(..., title="Label")
    value: str = Field(..., title="Value")


class DateField(BaseModel):
    id: str = Field(..., title="Id")
    label: str = Field(..., title="Label")
    occurrences: int = Field(..., title="Occurrences")
    type: Literal["date"] = Field(..., title="Type")
    date_format: str | None = Field(..., title="Date Format")
    start: str = Field(
        "",
        description="The template's date as YYYY-MM-DD, or empty.",
        title="Start",
    )


class DocumentRequest(BaseModel):
    answers: dict[str, str | bool] = Field(..., title="Answers")


class ErrorCode(StrEnum):
    INVALID_REQUEST = "invalid_request"
    REQUEST_NOT_ALLOWED = "request_not_allowed"
    TEMPLATE_NOT_FOUND = "template_not_found"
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


class TemplateSummary(BaseModel):
    id: UUID = Field(..., title="Id")
    name: str = Field(..., title="Name")
    uploaded_at: AwareDatetime = Field(..., title="Uploaded At")
    sha256: str = Field(..., pattern="^[0-9a-f]{64}$", title="Sha256")
    field_count: int = Field(..., title="Field Count")


class TextField(BaseModel):
    id: str = Field(..., title="Id")
    label: str = Field(..., title="Label")
    occurrences: int = Field(..., title="Occurrences")
    type: Literal["text"] = Field(..., title="Type")
    start: str = Field(
        "",
        description="The text that the template's control holds, or empty.",
        title="Start",
    )


class ChoiceField(BaseModel):
    id: str = Field(..., title="Id")
    label: str = Field(..., title="Label")
    occurrences: int = Field(..., title="Occurrences")
    type: Literal["choice"] = Field(..., title="Type")
    allows_other: bool = Field(..., title="Allows Other")
    options: list[ChoiceOption] = Field(..., title="Options")
    start: str = Field(
        "",
        description="What the template's list control shows, or empty.",
        title="Start",
    )


class ErrorResponse(BaseModel):
    code: ErrorCode
    message: str = Field(..., title="Message")


class Notice(BaseModel):
    code: NoticeCode
    message: str = Field(..., title="Message")


class TemplateField(
    RootModel[TextField | DateField | ChoiceField | CheckboxField]
):
    root: TextField | DateField | ChoiceField | CheckboxField = Field(
        ..., discriminator="type", title="TemplateField"
    )


class TemplateList(BaseModel):
    templates: list[TemplateSummary] = Field(..., title="Templates")


class Template(BaseModel):
    id: UUID = Field(..., title="Id")
    name: str = Field(..., title="Name")
    uploaded_at: AwareDatetime = Field(..., title="Uploaded At")
    sha256: str = Field(..., pattern="^[0-9a-f]{64}$", title="Sha256")
    fields: list[TemplateField] = Field(..., title="Fields")
    notices: list[Notice] = Field(..., title="Notices")
