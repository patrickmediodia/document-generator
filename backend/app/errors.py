"""Defines the refusal that clients are told about."""

from app import api_models


class RefusedError(Exception):
    """Carries a published error code and advice for the client."""

    def __init__(
        self,
        code: api_models.ErrorCode,
        message: str,
        *,
        close: bool = False,
    ) -> None:
        """Stores the refusal.

        Args:
            code: The published error code.
            message: What went wrong and what to do next.
            close: Whether to give up on what the client is still sending.
        """
        super().__init__(message)
        self.code = code
        self.message = message
        self.close = close
