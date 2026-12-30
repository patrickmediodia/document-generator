"""Keeps live sessions and replay protection in one server process."""

import asyncio
from collections.abc import Iterator
import contextlib
import contextvars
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
    ended: asyncio.Event = dataclasses.field(
        default_factory=asyncio.Event, compare=False
    )


@dataclasses.dataclass(frozen=True)
class _Logout:
    """Matches the identifiers in a verified logout without storing them."""

    subject: str | None
    sid: str | None

    def matches(self, session: Session) -> bool:
        """Returns whether all supplied identifiers match this session."""
        return (
            self.subject is None or self.subject == fingerprint(session.subject)
        ) and (self.sid is None or self.sid == fingerprint(session.sid or ""))


class Registry:
    """Serializes session changes and remembers used identifiers."""

    def __init__(self) -> None:
        """Starts without sessions or used tokens."""
        self._lock = threading.Lock()
        self._sessions: dict[str, tuple[Session, asyncio.TimerHandle]] = {}
        self._used: dict[str, float] = {}
        self._generation = 0
        self._logouts: dict[int, _Logout] = {}

    def generation(self) -> int:
        """Returns the last logout number when the browser begins sign-in."""
        with self._lock:
            return self._generation

    def _forget(self, generation: int) -> None:
        with self._lock:
            del self._logouts[generation]

    def _remove(self, key: str) -> None:
        if entry := self._sessions.pop(key, None):
            entry[1].cancel()
            entry[0].ended.set()

    def _expire(self) -> None:
        now = time.time()
        for key, (item, _) in list(self._sessions.items()):
            if item.expires <= now:
                self._remove(key)
        for key, end in list(self._used.items()):
            if end <= now:
                del self._used[key]

    def open(self, session: Session, generation: int) -> str:
        """Opens a session, expiring the oldest of twenty sessions.

        Returns:
            A fresh cookie.

        Raises:
            ValueError: The provider revoked this sign-in before it finished.
        """
        cookie = secrets.token_urlsafe(32)
        with self._lock:
            self._expire()
            if any(
                number > generation and logout.matches(session)
                for number, logout in self._logouts.items()
            ):
                raise ValueError
            others = [
                key
                for key, (item, _) in self._sessions.items()
                if item.subject == session.subject
            ]
            if len(others) >= 20:
                self._remove(others[0])
            key = fingerprint(cookie)
            # Only retain the lookup key, never the request context.
            timer = asyncio.get_running_loop().call_later(
                session.expires - time.time(),
                self.close,
                key,
                context=contextvars.Context(),
            )
            self._sessions[key] = session, timer
        return cookie

    def get(self, key: str) -> Session | None:
        """Returns the session only while it is live."""
        with self.locked(key) as session:
            return session

    @contextlib.contextmanager
    def locked(self, key: str) -> Iterator[Session | None]:
        """Excludes logout while a caller authorizes a one-time action.

        Yields:
            The live session or None. Never await inside the lock.
        """
        with self._lock:
            if entry := self._sessions.get(key):
                session, _ = entry
                if session.expires > time.time():
                    yield session
                    return
                self._remove(key)
            yield None

    def close(self, key: str) -> None:
        """Revokes a browser's session."""
        with self._lock:
            self._remove(key)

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
            logout = _Logout(
                fingerprint(subject) if subject else None,
                fingerprint(sid) if sid else None,
            )
            self._generation += 1
            self._logouts[self._generation] = logout
            # Cover the signed login cookie (600s) and exchange (5s).
            asyncio.get_running_loop().call_later(
                606, self._forget, self._generation
            )
            for cookie, (item, _) in list(self._sessions.items()):
                if logout.matches(item):
                    self._remove(cookie)
            return True
