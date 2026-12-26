"""Describes the error answers of operations."""

from app import api_models


def error(description: str) -> dict[str, object]:
    """Describes one error answer.

    Returns:
        What `responses` of an operation holds for its status.
    """
    return {"model": api_models.ErrorResponse, "description": description}
