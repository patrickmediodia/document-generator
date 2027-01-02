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
from pydantic import StrictBool


class Person(BaseModel):
    name: str = Field(..., title="Name")
    is_administrator: StrictBool = Field(..., title="Is Administrator")
    account_tag: str = Field(
        ...,
        description="Opaque account tag for this app. Gives no access.",
        pattern="^[0-9a-f]{64}$",
        title="Account Tag",
    )


class HealthResponse(BaseModel):
    status: Literal["ok"] = Field(..., title="Status")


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


class DocumentFormat(StrEnum):
    WORD = "word"
    PDF = "pdf"


class DocumentRequest(BaseModel):
    format: DocumentFormat
    answers: dict[str, str | StrictBool] = Field(..., title="Answers")


class ErrorCode(StrEnum):
    INVALID_REQUEST = "invalid_request"
    REQUEST_NOT_ALLOWED = "request_not_allowed"
    LOGIN_REQUIRED = "login_required"
    NOT_PERMITTED = "not_permitted"
    ACCOUNT_CHANGED = "account_changed"
    ATTACHMENT_UNAVAILABLE = "attachment_unavailable"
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
    PREVIEW_PENDING = "preview_pending"
    PREVIEW_UNAVAILABLE = "preview_unavailable"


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


class DeletedTemplate(BaseModel):
    id: UUID = Field(..., title="Id")
    name: str = Field(..., title="Name")
    deleted_at: AwareDatetime = Field(..., title="Deleted At")
    days_left: int = Field(
        ...,
        description="Days the app still has to run. 0: within a day.",
        ge=0,
        title="Days Left",
    )
    size: int = Field(
        ..., description="The bytes that its files take.", ge=0, title="Size"
    )
    sha256: str = Field(..., pattern="^[0-9a-f]{64}$", title="Sha256")
    may_delete: StrictBool = Field(
        ...,
        description="May this person delete it? Always true without sign-in.",
        title="May Delete",
    )
    uploaded_by: str | None = Field(
        ...,
        description="The uploader's name, if the app knows it.",
        title="Uploaded By",
    )


class TemplateSummary(BaseModel):
    id: UUID = Field(..., title="Id")
    name: str = Field(..., title="Name")
    uploaded_at: AwareDatetime = Field(..., title="Uploaded At")
    sha256: str = Field(..., pattern="^[0-9a-f]{64}$", title="Sha256")
    field_count: int = Field(..., ge=0, title="Field Count")
    may_delete: StrictBool = Field(
        ...,
        description="May this person delete it? Always true without sign-in.",
        title="May Delete",
    )
    uploaded_by: str | None = Field(
        ...,
        description="The uploader's name, if the app knows it.",
        title="Uploaded By",
    )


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


class Session(BaseModel):
    sign_in: StrictBool = Field(
        ...,
        description="Whether this app asks people to sign in.",
        title="Sign In",
    )
    person: Person | None = Field(
        ..., description="Who is signed in, if anyone."
    )
    sign_in_chooser: StrictBool = Field(
        False,
        description="Whether people choose how to sign in. Absent means false.",
        title="Sign In Chooser",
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


class ErrorResponse(BaseModel):
    code: ErrorCode
    message: str = Field(..., title="Message")
    same_name: TemplateName | None = Field(
        None, description="The gallery's template of this name, if any."
    )


class Notice(BaseModel):
    code: NoticeCode
    message: str = Field(..., title="Message")


class RecycleBin(BaseModel):
    templates: list[DeletedTemplate] = Field(..., title="Templates")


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
    may_delete: StrictBool = Field(
        ...,
        description="May this person delete it? Always true without sign-in.",
        title="May Delete",
    )
    uploaded_by: str | None = Field(
        ...,
        description="The uploader's name, if the app knows it.",
        title="Uploaded By",
    )


class StoredTemplate(BaseModel):
    id: UUID = Field(..., title="Id")
    name: str = Field(..., title="Name")
    uploaded_at: AwareDatetime = Field(..., title="Uploaded At")
    sha256: str = Field(..., pattern="^[0-9a-f]{64}$", title="Sha256")
    fields: list[TemplateField] = Field(..., title="Fields")
    notices: list[Notice] = Field(..., title="Notices")
    deleted_at: AwareDatetime | None = Field(
        None,
        description="When it went to the recycle bin, if it is there.",
        title="Deleted At",
    )
    same_name: TemplateName | None = Field(
        None, description="The gallery's template of this name, if any."
    )
    may_delete: StrictBool = Field(
        ...,
        description="May this person delete it? Always true without sign-in.",
        title="May Delete",
    )
    uploaded_by: str | None = Field(
        ...,
        description="The uploader's name, if the app knows it.",
        title="Uploaded By",
    )
