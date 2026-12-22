"""Generated from openapi.yaml by datamodel-code-generator."""

# Generated source follows the model generator's class and import conventions.
# pylint: disable=missing-class-docstring,direct-symbol-import

from typing import Literal

from pydantic import BaseModel
from pydantic import Field


class HealthResponse(BaseModel):
    status: Literal["ok"] = Field(..., title="Status")
