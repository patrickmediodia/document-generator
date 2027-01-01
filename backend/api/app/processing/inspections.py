"""Keeps immutable inspection results for a running installation."""

import collections
import hashlib
import sys
import threading
import uuid

import pydantic

from app.word import results

CAPACITY_BYTES = 64 * 1024 * 1024
REVISION = b"1"
_CHECKSUM_BYTES = hashlib.sha256().digest_size


def _key(identifier: uuid.UUID, sha256: str) -> bytes:
    return identifier.bytes + bytes.fromhex(sha256) + REVISION


def _checksum(key: bytes, data: bytes) -> bytes:
    digest = hashlib.sha256(key)
    digest.update(data)
    return digest.digest()


class Cache:
    """Shares checked metadata between uploads and fillings."""

    def __init__(self) -> None:
        """Starts empty when the application starts."""
        self._records: collections.OrderedDict[bytes, bytes] = (
            collections.OrderedDict()
        )
        self._lock = threading.Lock()
        self._bytes = 0

    def remember(
        self,
        identifier: uuid.UUID,
        sha256: str,
        scan: results.Accepted,
        limit: int,
    ) -> None:
        """Retains the checker's result before date starts are settled."""
        key = _key(identifier, sha256)
        data = scan.model_dump_json().encode()
        if len(data) > limit:
            return
        record = _checksum(key, data) + data
        with self._lock:
            previous = self._records.pop(key, None)
            if previous is not None:
                self._bytes -= sys.getsizeof(key) + sys.getsizeof(previous)
            self._records[key] = record
            self._bytes += sys.getsizeof(key) + sys.getsizeof(record)
            while (
                self._records
                and self._bytes + sys.getsizeof(self._records) > CAPACITY_BYTES
            ):
                oldest, removed = self._records.popitem(last=False)
                self._bytes -= sys.getsizeof(oldest) + sys.getsizeof(removed)

    def lookup(
        self, identifier: uuid.UUID, sha256: str, limit: int
    ) -> results.Accepted | None:
        """Looks up the inspection of a verified source.

        Returns:
            An independent copy of the result, or None on a miss.
        """
        key = _key(identifier, sha256)
        with self._lock:
            record = self._records.get(key)
            if record is not None:
                self._records.move_to_end(key)
        if record is None or len(record) > limit + _CHECKSUM_BYTES:
            return None
        data = record[_CHECKSUM_BYTES:]
        if record[:_CHECKSUM_BYTES] != _checksum(key, data):
            return None
        try:
            return results.Accepted.model_validate_json(data, strict=True)
        except pydantic.ValidationError:
            return None
