"""Defines the operations of the recycle bin."""

import uuid

import fastapi

from app import api_models
from app.routers import error_responses
from app.web import dependencies
from app.web import local_source

_INVALID = error_responses.error("The request is invalid.")
_NOT_SAVED = error_responses.error(
    "The template store is unavailable, or the disk is full."
)


router = fastapi.APIRouter(
    prefix="/api/recycle-bin",
    dependencies=[fastapi.Depends(local_source.require_local_source)],
    responses={**error_responses.PROTECTED},
)


@router.get(
    "",
    openapi_extra=error_responses.ACCOUNT,
    responses={
        503: error_responses.error("The template store is unavailable.")
    },
)
def list_recycle_bin(
    recycle_bin: dependencies.RecycleBinDep,
    account: dependencies.AccountDep,
) -> api_models.RecycleBin:
    """Returns every readable deleted template, the last deleted first."""
    return api_models.RecycleBin(templates=recycle_bin.entries(account))


@router.delete(
    "/{template_id}",
    openapi_extra=error_responses.ACCOUNT,
    status_code=204,
    responses={
        403: error_responses.DELETE_FORBIDDEN,
        404: error_responses.error(
            "The recycle bin has no template with this ID."
        ),
        422: _INVALID,
        503: _NOT_SAVED,
    },
)
def delete_for_good(
    template_id: uuid.UUID,
    recycle_bin: dependencies.RecycleBinDep,
    account: dependencies.AccountDep,
) -> None:
    """Removes one template in the recycle bin, and its file, for good."""
    recycle_bin.delete_for_good(template_id, account)


@router.post(
    "/{template_id}/restore",
    openapi_extra=error_responses.ACCOUNT,
    description="Brings a template in the recycle bin back to the gallery, with"
    " a number behind its name if another one has it by now. A template that"
    " is in the gallery stays as it is.",
    responses={
        404: error_responses.error("No template has this ID."),
        422: _INVALID,
        503: _NOT_SAVED,
    },
)
def restore_template(
    template_id: uuid.UUID,
    recycle_bin: dependencies.RecycleBinDep,
    account: dependencies.AccountDep,
) -> api_models.Template:
    """Brings a template in the recycle bin back to the gallery.

    Returns:
        The template as it is in the gallery.
    """
    return recycle_bin.restore(template_id, account)
