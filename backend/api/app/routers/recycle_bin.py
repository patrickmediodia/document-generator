"""Defines the operations of the recycle bin."""

import uuid

import fastapi

from app import api_models
from app.web import dependencies
from app.web import local_source


def _error(description: str) -> dict[str, object]:
    return {"model": api_models.ErrorResponse, "description": description}


_INVALID = _error("The request is invalid.")
_NOT_SAVED = _error("The template store is unavailable, or the disk is full.")


router = fastapi.APIRouter(
    prefix="/api/recycle-bin",
    dependencies=[fastapi.Depends(local_source.require_local_source)],
    responses={403: _error("The request came from another website or host.")},
)


@router.get("", responses={503: _error("The template store is unavailable.")})
def list_recycle_bin(
    recycle_bin: dependencies.RecycleBinDep,
) -> api_models.RecycleBin:
    """Returns every readable deleted template, the last deleted first."""
    return api_models.RecycleBin(templates=recycle_bin.entries())


@router.delete(
    "/{template_id}",
    status_code=204,
    responses={
        404: _error("The recycle bin has no template with this ID."),
        422: _INVALID,
        503: _NOT_SAVED,
    },
)
def delete_for_good(
    template_id: uuid.UUID, recycle_bin: dependencies.RecycleBinDep
) -> None:
    """Removes one template in the recycle bin, and its file, for good."""
    recycle_bin.delete_for_good(template_id)


@router.post(
    "/{template_id}/restore",
    description="Brings a template in the recycle bin back to the gallery, with"
    " a number behind its name if another one has it by now. A template that"
    " is in the gallery stays as it is.",
    responses={
        404: _error("No template has this ID."),
        422: _INVALID,
        503: _NOT_SAVED,
    },
)
def restore_template(
    template_id: uuid.UUID, recycle_bin: dependencies.RecycleBinDep
) -> api_models.Template:
    """Brings a template in the recycle bin back to the gallery.

    Returns:
        The template as it is in the gallery.
    """
    return recycle_bin.restore(template_id)
