"""Keeps the library from being replaced while somebody uses it."""

from collections.abc import Iterator
import contextlib
import pathlib

from app import errors
from app.library import folder_lock


@contextlib.contextmanager
def shared(directory: pathlib.Path) -> Iterator[None]:
    """Uses the library, beside others who do, as the app and `save` do.

    Args:
        directory: The data directory, which is created if it is missing.

    Yields:
        Nothing. The library is not restored until the block ends.

    Raises:
        LockedError: It is being restored.
        StartError: The directory cannot be created or opened.
    """
    with contextlib.ExitStack() as held:
        try:
            directory.mkdir(mode=0o700, parents=True, exist_ok=True)
            held.enter_context(
                folder_lock.held(
                    directory,
                    exclusive=False,
                    refusal=f"The library in {directory} is being restored."
                    " Start again when that has ended.",
                )
            )
        except OSError as error:
            message = errors.unopened_message(directory, error)
            raise errors.StartError(message) from error
        yield


@contextlib.contextmanager
def alone(directory: pathlib.Path) -> Iterator[None]:
    """Takes the library for oneself, to replace it.

    Args:
        directory: The data directory, which is created if it is missing.

    Yields:
        Nothing. Nobody else uses the library until the block ends.

    Raises:
        LockedError: Somebody uses it.
        OSError: The directory cannot be created or opened.
    """
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    with folder_lock.held(
        directory,
        exclusive=True,
        refusal="The app is running, or the library is being saved or"
        " checked. Stop the app with"
        " `docker compose -f docker/compose.yaml stop app`, then restore.",
    ):
        yield
