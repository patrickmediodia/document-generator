"""Defines the refusal that clients are told about."""

from app import api_models


class RefusedError(Exception):
    """Carries a published error code and advice for the client."""

    def __init__(self, code: api_models.ErrorCode, message: str) -> None:
        """Stores the refusal.

        Args:
            code: The published error code.
            message: What went wrong and what to do next.
        """
        super().__init__(message)
        self.code = code
        self.message = message
