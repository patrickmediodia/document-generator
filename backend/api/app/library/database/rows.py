"""Reads stored rows back as templates."""

from collections.abc import Sequence
import json

import sqlalchemy as sa

from app import api_models
from app.library.database import people
from app.library.database import tables
from app.library.database import values


def current_templates(
    account: values.Account | None,
) -> sa.Select[str, str, str, str, str, str, bool, str | None]:
    """Selects what `template` takes, for each template's current version.

    Returns:
        The query, which the caller narrows.
    """
    return (
        sa.select(
            tables.Template.id,
            tables.Template.name,
            tables.Version.uploaded_at,
            tables.Version.sha256,
            tables.Version.fields,
            tables.Version.notices,
            people.may_delete(account),
            tables.Person.name,
        )
        .select_from(tables.Template)
        .outerjoin(tables.Person)
        .join(
            tables.Version,
            sa.and_(
                tables.Version.template_id == tables.Template.id,
                tables.Version.number == tables.Template.current_version,
            ),
        )
    )


def template(
    row: sa.Row[str, str, str, str, str, str, bool, str | None],
) -> api_models.Template:
    """Returns the current template with this viewer's permissions."""
    *details, allowed, uploader = row
    return from_details(details, allowed=allowed, uploader=uploader)


def from_details(
    row: Sequence[str], *, allowed: bool, uploader: str | None
) -> api_models.Template:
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
            "may_delete": allowed,
            "uploaded_by": uploader,
            "name": name,
            "uploaded_at": uploaded_at,
            "sha256": sha256,
            "fields": json.loads(fields),
            "notices": json.loads(notices),
        }
    )
