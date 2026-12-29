"""Reads stored rows back as templates."""

from collections.abc import Sequence
import json

import sqlalchemy as sa

from app import api_models
from app.library.database import tables


def current_templates() -> sa.Select[str, str, str, str, str, str]:
    """Selects what `template` takes, for each template's current version.

    Returns:
        The query, which the caller narrows.
    """
    return sa.select(
        tables.Template.id,
        tables.Template.name,
        tables.Version.uploaded_at,
        tables.Version.sha256,
        tables.Version.fields,
        tables.Version.notices,
    ).join(
        tables.Version,
        sa.and_(
            tables.Version.template_id == tables.Template.id,
            tables.Version.number == tables.Template.current_version,
        ),
    )


def template(row: Sequence[str]) -> api_models.Template:
    """Reads a template from a row of `current_templates`, or one like it.

    Returns:
        The template.

    Raises:
        ValueError: A value is not what a template can have.
    """
    identifier, name, uploaded_at, sha256, fields, notices = row
    return api_models.Template.model_validate(
        {
            "id": identifier,
            "may_delete": True,
            "uploaded_by": None,
            "name": name,
            "uploaded_at": uploaded_at,
            "sha256": sha256,
            "fields": json.loads(fields),
            "notices": json.loads(notices),
        }
    )
