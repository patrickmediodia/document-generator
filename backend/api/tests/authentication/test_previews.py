"""Checks how many stored reads members can have in progress."""

import contextlib

import pytest

from app import api_models
from app import errors
from app.authentication import previews

_OWN = (
    "You already have several previews loading. Wait for one to finish, then "
    "try again."
)
_EVERYONE = "Many previews are being sent. Try again later."


def _busy(pool: previews.Previews, person: str, message: str) -> None:
    with pytest.raises(errors.RefusedError) as refused, pool.hold(person):
        pytest.fail("A place was free.")
    assert refused.value.code == api_models.ErrorCode.SERVER_BUSY
    assert refused.value.message == message


def test_limits_each_person_before_everyone() -> None:
    """Names the person's own limit, and otherwise nothing about anyone."""
    pool = previews.Previews(2, 3)
    with pool.hold("first"), pool.hold("first"):
        _busy(pool, "first", _OWN)
        with pool.hold("second"):
            _busy(pool, "second", _EVERYONE)
            _busy(pool, "first", _OWN)


def test_frees_a_place_however_the_read_ends() -> None:
    """A finished and a failed read both give their place back."""
    pool = previews.Previews(1, 1)
    for error in (None, OSError, None):
        with (
            contextlib.suppress(OSError),
            pool.hold("first"),
        ):
            if error:
                raise error
    with pool.hold("second"):
        _busy(pool, "first", _EVERYONE)
