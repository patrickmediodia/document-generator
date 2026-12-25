"""Defines the errors that one part of the app raises for another."""

from app import api_models


class StorageError(Exception):
    """Templates cannot be read or saved."""


class DamagedFileError(StorageError):
    """The file of a template is missing or damaged."""


class StartError(StorageError):
    """The library cannot be opened. The message says why and what to do."""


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
