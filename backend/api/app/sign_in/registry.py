"""Keeps live sessions and replay protection in one server process."""

import dataclasses
import hashlib
import secrets
import threading
import time

from app import api_models

COOKIE = "__Host-session"


def fingerprint(value: str) -> str:
    """Returns the lookup key without retaining the browser's secret."""
    return hashlib.sha256(value.encode()).hexdigest()


@dataclasses.dataclass(frozen=True, repr=False)
class Session:
    """An identity verified at the installation's one issuer."""

    subject: str
    sid: str | None
    person: api_models.Person
    expires: int


class Registry:
    """Serializes session changes and remembers used identifiers."""

    def __init__(self) -> None:
        """Starts without sessions or used tokens."""
        self._lock = threading.Lock()
        self._sessions: dict[str, Session] = {}
        self._used: dict[str, float] = {}

    def _expire(self) -> None:
        now = time.time()
        for key, item in list(self._sessions.items()):
            if item.expires <= now:
                del self._sessions[key]
        for key, end in list(self._used.items()):
            if end <= now:
                del self._used[key]

    def open(self, session: Session) -> str:
        """Returns a fresh cookie, expiring the oldest of twenty sessions."""
        cookie = secrets.token_urlsafe(32)
        with self._lock:
            self._expire()
            others = [
                key
                for key, item in self._sessions.items()
                if item.subject == session.subject
            ]
            if len(others) >= 20:
                self._sessions.pop(others[0])
            self._sessions[fingerprint(cookie)] = session
        return cookie

    def get(self, key: str) -> Session | None:
        """Returns the session only while it is live."""
        with self._lock:
            self._expire()
            return self._sessions.get(key)

    def close(self, key: str) -> None:
        """Revokes a browser's session."""
        with self._lock:
            self._sessions.pop(key, None)

    def consume(self, state: str) -> bool:
        """Returns true only for the first use of a signed login state."""
        with self._lock:
            self._expire()
            key = fingerprint(state)
            if key in self._used:
                return False
            self._used[key] = time.time() + 601
            return True

    def revoke(self, jti: str, subject: str | None, sid: str | None) -> bool:
        """Applies a signed logout once, matching all identifiers it carries.

        Returns:
            False if this logout was already used.
        """
        with self._lock:
            self._expire()
            key = "logout-" + fingerprint(jti)
            if key in self._used:
                return False
            self._used[key] = time.time() + 181
            for cookie, item in list(self._sessions.items()):
                if (subject is None or item.subject == subject) and (
                    sid is None or item.sid == sid
                ):
                    del self._sessions[cookie]
            return True
