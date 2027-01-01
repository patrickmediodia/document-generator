"""Runs the programs that check and fill documents, and reads their answers."""

import asyncio
import hashlib
import logging
import pathlib
import sys
from typing import NamedTuple
import uuid

import pydantic

from app import api_models
from app import errors
from app.processing import inspections
from app.processing import limited_process
from app.word import fill
from app.word import results
from app.word import sample
from app.word.filling import order
from app.word.isolation import isolated
from app.word.isolation import system_calls

CHECK_COMMAND = (sys.executable, "-B", "-m", "app.word.check")
FILL_COMMAND = (sys.executable, "-B", "-m", "app.word.fill")
_SIZE_COMMAND = (sys.executable, "-B", "-m", "app.word.sizing")
RUN_SECONDS = 10.0
MAX_RESULT_BYTES = 8 * 1024 * 1024
_MAX_SIZE_BYTES = len(b"31680 31680")
# A file of 10 MB with 5 million characters added to it, and room to spare.
MAX_DOCUMENT_BYTES = 48 * 1024 * 1024
# The child finds the app package here, as it has no environment.
_APP_PARENT = pathlib.Path(__file__).resolve().parents[2]
_LOGGER = logging.getLogger("uvicorn.error")

_FAILED = (
    api_models.ErrorCode.CHECK_FAILED,
    (
        "This document could not be checked. Save it in Word as a new file, "
        "or make it simpler, then upload that file."
    ),
)
_NOT_FILLED = (
    api_models.ErrorCode.CHECK_FAILED,
    (
        "This document could not be filled. Shorten the answers, or make the "
        "document simpler in Word and upload it again."
    ),
)
_CANNOT_CHECK = (
    api_models.ErrorCode.SERVER_BUSY,
    "Files cannot be checked just now. Try again in a minute.",
)
_CANNOT_FILL = (
    api_models.ErrorCode.SERVER_BUSY,
    "Documents cannot be filled just now. Try again in a minute.",
)
_Failure = tuple[api_models.ErrorCode, str]


class _Refusals(NamedTuple):
    """What to say when a process does not do its work."""

    failed: _Failure
    unstarted: _Failure


_UPLOAD = _Refusals(_FAILED, _CANNOT_CHECK)
_FILLING = _Refusals(_NOT_FILLED, _CANNOT_FILL)


def _require_success(status: int, refusals: _Refusals) -> None:
    """Judges how the process ended.

    Raises:
        errors.RefusedError: It could not set its limits or did not end well.
    """
    if status == isolated.SETUP_FAILED_EXIT:
        _LOGGER.warning(
            "A document process could not set its limits or its filter of "
            "system calls. The rules of a container can forbid both."
        )
        raise errors.RefusedError(*refusals.unstarted)
    if status != 0:
        _LOGGER.warning("A document process ended with status %d.", status)
        raise errors.RefusedError(*refusals.failed)


def _parse(output: bytes, failure: _Failure) -> results.Result:
    """Reads an answer, if it has the expected shape.

    Returns:
        The answer.

    Raises:
        errors.RefusedError: It has another shape.
    """
    adapter: pydantic.TypeAdapter[results.Result] = pydantic.TypeAdapter(
        results.Result
    )
    try:
        return adapter.validate_json(output, strict=True)
    except pydantic.ValidationError as error:
        # The error quotes the answer, which can hold document content.
        _LOGGER.warning("A document process answered in another shape.")
        raise errors.RefusedError(*failure) from error


class Source(NamedTuple):
    """A stored template and its verified file."""

    identifier: uuid.UUID
    content: bytes


class DocumentPrograms:
    """Checks and fills documents, each in a process of its own."""

    def __init__(
        self,
        check_command: tuple[str, ...] = CHECK_COMMAND,
        seconds: float = RUN_SECONDS,
        fill_command: tuple[str, ...] = FILL_COMMAND,
    ) -> None:
        """Sets the programs and their time limit.

        Args:
            check_command: The checking program and its arguments.
            seconds: How long one process can take.
            fill_command: The filling program and its arguments.
        """
        self._check_command = check_command
        self._seconds = seconds
        self._fill_command = fill_command
        self._inspections = inspections.Cache()

    async def _run(
        self,
        command: tuple[str, ...],
        data: bytes,
        limit: int,
        refusals: _Refusals,
    ) -> bytes:
        """Runs one program on some input.

        Returns:
            What it wrote.

        Raises:
            errors.RefusedError: It cannot run, or did not end well.
        """
        try:
            output, status = await limited_process.run(
                command,
                data,
                directory=_APP_PARENT,
                seconds=self._seconds,
                max_output_bytes=limit,
            )
        except limited_process.StartError as error:
            _LOGGER.warning("A document process cannot start: %s", error)
            raise errors.RefusedError(*refusals.unstarted) from error
        except limited_process.TimeLimitError as error:
            _LOGGER.warning("A document process was stopped at its time limit.")
            raise errors.RefusedError(*refusals.failed) from error
        except limited_process.OutputLimitError as error:
            raise errors.RefusedError(*refusals.failed) from error
        _require_success(status, refusals)
        return output

    async def _accepted(
        self, content: bytes, refusals: _Refusals
    ) -> results.Accepted:
        """Runs the checking program.

        Returns:
            What it found.

        Raises:
            errors.RefusedError: The file cannot be used, or the run failed.
        """
        output = await self._run(
            self._check_command, content, MAX_RESULT_BYTES, refusals
        )
        result = await asyncio.to_thread(_parse, output, refusals.failed)
        if isinstance(result, results.Refused):
            raise errors.RefusedError(result.code, result.message)
        return result

    async def check(self, content: bytes) -> results.Accepted:
        """Checks an uploaded document.

        Args:
            content: The file.

        Returns:
            Its fields and notices, and what filling needs.

        Raises:
            errors.RefusedError: The file cannot be used or checked.
        """
        return await self._accepted(content, _UPLOAD)

    def remember(
        self, identifier: uuid.UUID, sha256: str, scan: results.Accepted
    ) -> None:
        """Keeps an immutable copy of the inspection for this file."""
        self._inspections.remember(identifier, sha256, scan, MAX_RESULT_BYTES)

    async def find_fields(self, source: Source) -> results.Accepted:
        """Finds fields for filling, checking again if needed.

        Args:
            source: The stored template.

        Returns:
            Its fields, and what filling needs.

        Raises:
            errors.RefusedError: The file cannot be used or filled.
        """
        digest = (
            await asyncio.to_thread(hashlib.sha256, source.content)
        ).hexdigest()
        record = await asyncio.to_thread(
            self._inspections.lookup,
            source.identifier,
            digest,
            MAX_RESULT_BYTES,
        )
        if record is not None:
            return record
        scan = await self._accepted(source.content, _FILLING)
        await asyncio.to_thread(self.remember, source.identifier, digest, scan)
        return scan

    async def fill(self, content: bytes, written: order.Order) -> bytes:
        """Fills a document that has been checked.

        Args:
            content: The file.
            written: What to fill it with.

        Returns:
            The filled package.

        Raises:
            errors.RefusedError: The file cannot be used or filled.
        """
        data = await asyncio.to_thread(fill.request, content, written)
        output = await self._run(
            self._fill_command, data, MAX_DOCUMENT_BYTES, _FILLING
        )
        if output.startswith(b"PK"):
            return output
        result = _parse(output, _NOT_FILLED)
        if isinstance(result, results.Refused):
            raise errors.RefusedError(result.code, result.message)
        raise errors.RefusedError(*_NOT_FILLED)

    async def page_size(self, document: bytes) -> bytes:
        """Returns the isolated first-section measurement, or an empty reply."""
        return await self._run(
            _SIZE_COMMAND, document, _MAX_SIZE_BYTES, _FILLING
        )

    async def verify(self) -> None:
        """Checks and fills the built-in sample, to find a broken program.

        Raises:
            RuntimeError: The sample cannot be checked or filled, or this
                processor cannot run the programs' filter.
        """
        reason = system_calls.unsupported_reason()
        if reason is not None:
            raise RuntimeError(reason)
        try:
            await self.check(sample.build())
            await self._run(
                self._fill_command,
                fill.sample_request(),
                MAX_DOCUMENT_BYTES,
                _FILLING,
            )
        except errors.RefusedError as error:
            raise RuntimeError(
                f"The built-in sample cannot be checked and filled: {error}"
            ) from error
