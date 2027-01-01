"""Checks how many places one person and everyone can hold."""

import contextlib

import pytest

from app import api_models
from app import errors
from app.authentication import places

_OWN = "You hold all your places."
_EVERYONE = "Every place is held."


def _places(per_person: int, overall: int) -> places.Places:
    return places.Places(per_person, overall, _OWN, _EVERYONE)


def _busy(pool: places.Places, person: str, message: str) -> None:
    with pytest.raises(errors.RefusedError) as refused, pool.hold(person):
        pytest.fail("A place was free.")
    assert refused.value.code == api_models.ErrorCode.SERVER_BUSY
    assert refused.value.message == message


def test_limits_each_person_before_everyone() -> None:
    """Names the person's own limit, and otherwise nothing about anyone."""
    pool = _places(2, 3)
    with pool.hold("first"), pool.hold("first"):
        _busy(pool, "first", _OWN)
        with pool.hold("second"):
            _busy(pool, "second", _EVERYONE)
            _busy(pool, "first", _OWN)


def test_frees_a_place_however_the_block_ends() -> None:
    """A finished and a failed block both give their place back."""
    pool = _places(1, 1)
    for error in (None, OSError, None):
        with (
            contextlib.suppress(OSError),
            pool.hold("first"),
        ):
            if error:
                raise error
    with pool.hold("second"):
        _busy(pool, "first", _EVERYONE)
