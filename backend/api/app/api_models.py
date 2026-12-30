"""Generated from openapi.yaml by datamodel-code-generator."""

# Generated source follows the model generator's class and import conventions.
# pylint: disable=missing-class-docstring,direct-symbol-import

from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime
from pydantic import BaseModel
from pydantic import Field
from pydantic import StrictBool

from app.shared_models import CheckboxField
from app.shared_models import ChoiceField
from app.shared_models import ChoiceOption
from app.shared_models import DateField
from app.shared_models import ErrorCode
from app.shared_models import Notice
from app.shared_models import NoticeCode
from app.shared_models import TemplateField
from app.shared_models import TemplateName
from app.shared_models import TextField

__all__ = [
    "CheckboxField",
    "ChoiceField",
    "ChoiceOption",
    "DateField",
    "DeletedTemplate",
    "DocumentRequest",
    "ErrorCode",
    "ErrorResponse",
    "HealthResponse",
    "Notice",
    "NoticeCode",
    "Person",
    "RecycleBin",
    "Session",
    "StoredTemplate",
    "Template",
    "TemplateField",
    "TemplateList",
    "TemplateName",
    "TemplateSummary",
    "TextField",
]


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


class DocumentRequest(BaseModel):
    answers: dict[str, str | StrictBool] = Field(..., title="Answers")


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


class Session(BaseModel):
    sign_in: StrictBool = Field(
        ...,
        description="Whether this app asks people to sign in.",
        title="Sign In",
    )
    person: Person | None = Field(
        ..., description="Who is signed in, if anyone."
    )


class ErrorResponse(BaseModel):
    code: ErrorCode
    message: str = Field(..., title="Message")
    same_name: TemplateName | None = Field(
        None, description="The gallery's template of this name, if any."
    )


class RecycleBin(BaseModel):
    templates: list[DeletedTemplate] = Field(..., title="Templates")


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
